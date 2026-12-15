"""Privacy-safe diagnostic trace records for agent/provider failures."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class FailureCategory(StrEnum):
    MODEL_REASONING = "model_reasoning"
    PROVIDER_PROTOCOL = "provider_protocol"
    CONTEXT_TRUNCATION = "context_truncation"
    RETRIEVAL = "retrieval"
    TOOL_SCHEMA = "tool_schema"
    ORCHESTRATION_STATE = "orchestration_state"
    EXECUTION_SAFETY = "execution_safety"
    VALIDATION = "validation"


_SECRET_KEY = re.compile(r"(secret|token|password|authorization|api[_-]?key|credential)", re.I)
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*")
_KEY_VALUE = re.compile(
    r"(?i)\b((?:[a-z0-9]+[_-])*(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|private[_-]?key|token|password|secret|credential)|x-api-key)(\s*[:=]\s*)([^\s,;&]+)"
)
_MAX_NODES = 1000
_MAX_ITEMS = 100
_MAX_STRING = 2000
# Recognize common credential formats even when a caller stores them in a
# generic "message" field instead of a field whose name reveals its purpose.
# These patterns are deliberately format-specific to avoid redacting ordinary
# identifiers such as short "sk-" labels.
_INLINE_SECRETS = (
    re.compile(r"(?i)\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{24,}\b"),
)
_PEM_PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?"
    r"-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    re.DOTALL,
)


def _redact(value: Any, depth: int, budget: list[int]) -> Any:
    """Shared-budget traversal prevents wide/deep metadata from exploding in size."""
    budget[0] += 1
    if budget[0] > _MAX_NODES:
        return "[NODE_LIMIT]"
    if depth > 8:
        return "[DEPTH_LIMIT]"
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in list(value.items())[:_MAX_ITEMS]:
            safe_key = str(key)[:128]
            result[safe_key] = (
                "[REDACTED]" if _SECRET_KEY.search(safe_key)
                else _redact(item, depth + 1, budget)
            )
            if budget[0] >= _MAX_NODES:
                break
        return result
    if isinstance(value, (list, tuple)):
        result = []
        for item in list(value)[:_MAX_ITEMS]:
            result.append(_redact(item, depth + 1, budget))
            if budget[0] >= _MAX_NODES:
                break
        return result
    if isinstance(value, str):
        text = value[:_MAX_STRING]
        # Remove PEM material and common inline credentials even when they appear
        # inside otherwise innocuous provider error strings.
        text = _PEM_PRIVATE_KEY.sub("[REDACTED_PRIVATE_KEY]", text)
        text = _BEARER.sub("Bearer [REDACTED]", text)
        text = _KEY_VALUE.sub(r"\1\2[REDACTED]", text)
        for pattern in _INLINE_SECRETS:
            text = pattern.sub("[REDACTED_CREDENTIAL]", text)
        return text
    if isinstance(value, float) and not math.isfinite(value):
        return "[NON_FINITE_NUMBER]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return f"[UNSUPPORTED:{type(value).__name__}]"


def redact(value: Any, *, depth: int = 0) -> Any:
    """Bound and redact untrusted metadata with one global traversal budget."""
    return _redact(value, depth, [0])


def _validate_metric(name: str, value: int | None) -> None:
    """Metrics are integral counters; bool must not pass as an int in Python."""
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError(f"{name} must be a non-negative integer or None")


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    trace_id: str
    task_id: str
    stage: str
    category: FailureCategory
    provider: str | None = None
    model_id: str | None = None
    duration_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_name: str | None = None
    error_code: str | None = None
    metadata: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize bounded metadata; callers must not attach raw prompts/files."""
        _validate_metric("duration_ms", self.duration_ms)
        _validate_metric("input_tokens", self.input_tokens)
        _validate_metric("output_tokens", self.output_tokens)
        result = asdict(self)
        result["category"] = self.category.value
        result["metadata"] = redact(self.metadata or {})
        return result

"""Privacy-safe, bounded diagnostic events for agent and provider execution.

Trace records deliberately exclude prompts, file contents, tool arguments, and
credential values. Callers attach only operational metadata and failure class.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any
from uuid import UUID

MAX_ATTRIBUTE_COUNT = 32
MAX_STRING_LENGTH = 512
_SECRET_KEY = re.compile(r"(?:api[_-]?key|authorization|cookie|password|secret|token)", re.I)
_BEARER = re.compile(r"(?i)\b(bearer)\s+[^\s,;]+")
_KEY_VALUE = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client_secret)"
    r"(\s*[:=]\s*)[^\s,;]+"
)


class FailureCategory(StrEnum):
    MODEL_REASONING = "model_reasoning"
    PROVIDER_PROTOCOL = "provider_protocol"
    CONTEXT_TRUNCATION = "context_truncation"
    RETRIEVAL = "retrieval"
    TOOL_SCHEMA = "tool_schema"
    ORCHESTRATION_STATE = "orchestration_state"
    EXECUTION = "execution"
    VALIDATION = "validation"


def _safe_text(value: str) -> str:
    text = value[:MAX_STRING_LENGTH]
    text = _BEARER.sub(r"\1 [REDACTED]", text)
    return _KEY_VALUE.sub(r"\1\2[REDACTED]", text)


def sanitize_metadata(value: Any, *, _depth: int = 0) -> Any:
    """Return JSON-safe, bounded metadata; secret-like keys are always redacted."""
    if _depth > 4:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for index, (key, child) in enumerate(value.items()):
            if index >= MAX_ATTRIBUTE_COUNT:
                result["_truncated"] = True
                break
            if not isinstance(key, str):
                continue
            result[key[:80]] = (
                "[REDACTED]" if _SECRET_KEY.search(key)
                else sanitize_metadata(child, _depth=_depth + 1)
            )
        return result
    if isinstance(value, (list, tuple)):
        return [sanitize_metadata(item, _depth=_depth + 1) for item in value[:MAX_ATTRIBUTE_COUNT]]
    if isinstance(value, str):
        return _safe_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return f"<{type(value).__name__}>"


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    trace_id: str
    category: FailureCategory | None
    component: str
    operation: str
    outcome: str
    duration_ms: int
    provider: str | None = None
    model_id: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_hit: bool | None = None
    metadata: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        try:
            UUID(self.trace_id)
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("trace_id must be a UUID") from exc
        for field_name in ("component", "operation", "outcome"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value or len(value) > 80:
                raise ValueError(f"{field_name} must be a non-empty string of at most 80 chars")
        if isinstance(self.duration_ms, bool) or not isinstance(self.duration_ms, int) or self.duration_ms < 0:
            raise ValueError("duration_ms must be a non-negative integer")
        for field_name in ("input_tokens", "output_tokens"):
            value = getattr(self, field_name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError(f"{field_name} must be a non-negative integer")
        for field_name in ("provider", "model_id"):
            value = getattr(self, field_name)
            if value is not None and (not isinstance(value, str) or len(value) > 128):
                raise ValueError(f"{field_name} must be a string of at most 128 chars")
        if self.metadata is not None and not isinstance(self.metadata, dict):
            raise ValueError("metadata must be an object")

    def to_dict(self) -> dict[str, Any]:
        """Serialize only validated fields and sanitized metadata."""
        data = asdict(self)
        data["category"] = self.category.value if self.category is not None else None
        data["metadata"] = sanitize_metadata(self.metadata or {})
        return data

"""Privacy-safe diagnostic trace records for agent/provider failures."""
from __future__ import annotations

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
    r"(?i)\\b((?:[a-z0-9]+[_-])*(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|private[_-]?key|token|password|secret|credential)|x-api-key)(\\s*[:=]\\s*)([^\\s,;&]+)"
)


def redact(value: Any, *, depth: int = 0) -> Any:
    """Bound and redact untrusted metadata before it enters a trace."""
    if depth > 8:
        return "[DEPTH_LIMIT]"
    if isinstance(value, dict):
        return {
            str(key)[:128]: "[REDACTED]" if _SECRET_KEY.search(str(key))
            else redact(item, depth=depth + 1)
            for key, item in list(value.items())[:100]
        }
    if isinstance(value, (list, tuple)):
        return [redact(item, depth=depth + 1) for item in list(value)[:100]]
    if isinstance(value, str):
        text = value[:2000]
        text = _BEARER.sub("Bearer [REDACTED]", text)
        return _KEY_VALUE.sub(r"\1\2[REDACTED]", text)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return f"[UNSUPPORTED:{type(value).__name__}]"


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
        if self.duration_ms is not None and self.duration_ms < 0:
            raise ValueError("duration_ms cannot be negative")
        if any(v is not None and v < 0 for v in (self.input_tokens, self.output_tokens)):
            raise ValueError("token counts cannot be negative")
        result = asdict(self)
        result["category"] = self.category.value
        result["metadata"] = redact(self.metadata or {})
        return result

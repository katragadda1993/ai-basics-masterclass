"""Privacy-safe, typed diagnostic events for agent/provider/tool execution.

Trace events intentionally capture metadata, not prompts, source files, tool arguments,
or raw provider responses. Callers must opt into a small allowlisted metadata map.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any
from uuid import uuid4


class FailureCategory(StrEnum):
    MODEL_REASONING = "model_reasoning"
    PROVIDER_PROTOCOL = "provider_protocol"
    CONTEXT_TRUNCATION = "context_truncation"
    RETRIEVAL = "retrieval"
    TOOL_SCHEMA = "tool_schema"
    ORCHESTRATION_STATE = "orchestration_state"
    EXECUTION = "execution"
    VALIDATION = "validation"


_SECRET_KEY = re.compile(r"(?:secret|token|password|authorization|api[_-]?key|credential)", re.I)
_PRIVATE_KEY = re.compile(r"(?:prompt|content|arguments?|source|response_body|raw_output)", re.I)
_MAX_STRING = 256
_MAX_ITEMS = 32


def _safe_metadata(value: Any, *, depth: int = 0) -> Any:
    """Bound metadata and redact secret-like keys before serialization."""
    if depth > 4:
        return "[depth-limited]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:_MAX_STRING]
    if isinstance(value, (list, tuple)):
        return [_safe_metadata(item, depth=depth + 1) for item in value[:_MAX_ITEMS]]
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for index, (key, item) in enumerate(value.items()):
            if index >= _MAX_ITEMS:
                result["_truncated"] = True
                break
            safe_key = str(key)[:80]
            if _SECRET_KEY.search(safe_key):
                result[safe_key] = "[redacted]"
            elif _PRIVATE_KEY.search(safe_key):
                result[safe_key] = "[omitted]"
            else:
                result[safe_key] = _safe_metadata(item, depth=depth + 1)
        return result
    return f"[unsupported:{type(value).__name__}]"


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    """A sanitized, correlatable failure record; never a transcript container."""

    event: str
    component: str
    outcome: str
    failure_category: FailureCategory | None = None
    correlation_id: str = ""
    provider_id: str | None = None
    model_id: str | None = None
    duration_ms: int | None = None
    retryable: bool = False
    metadata: dict[str, Any] | None = None
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        for name in ("event", "component", "outcome"):
            value = getattr(self, name)
            if not value or len(value) > 80:
                raise ValueError(f"{name} must contain 1..80 characters")
        if self.duration_ms is not None and self.duration_ms < 0:
            raise ValueError("duration_ms must be non-negative")
        if self.provider_id is not None and len(self.provider_id) > 80:
            raise ValueError("provider_id is too long")
        if self.model_id is not None and len(self.model_id) > 120:
            raise ValueError("model_id is too long")
        if not self.correlation_id:
            object.__setattr__(self, "correlation_id", str(uuid4()))
        elif len(self.correlation_id) > 80:
            raise ValueError("correlation_id is too long")
        object.__setattr__(self, "metadata", _safe_metadata(self.metadata or {}))

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready representation with no raw payload fields."""
        result = asdict(self)
        if self.failure_category is not None:
            result["failure_category"] = self.failure_category.value
        return result

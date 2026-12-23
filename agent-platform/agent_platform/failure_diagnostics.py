""""Privacy-safe, bounded failure diagnostics for agent runs.

Trace events contain operational metadata only. They never accept prompts,
repository excerpts, tool arguments, response bodies, or credential values.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import json
import re
from types import MappingProxyType
from typing import Mapping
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


_SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization[ ]*[:=][ ]*bearer[ ]+)[^ ,;]+"),
    re.compile(r"(?i)((?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)[ ]*[:=][ ]*)[^ ,;]+"),
    re.compile(r"(?i)(sk-[a-z0-9_-]{8,})"),
)
_SAFE_KEY = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_ALLOWED_METADATA = frozenset({
    "provider_id", "model_id", "api_protocol", "stage", "tool_name",
    "http_status", "attempt", "input_tokens", "output_tokens",
    "context_limit", "duration_ms", "retryable",
})


def _redact(value: str) -> str:
    result = value[:512]
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub(r"\1[REDACTED]" if pattern.groups else "[REDACTED]", result)
    return result


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    trace_id: str
    task_id: str
    category: FailureCategory
    error_code: str
    message: str
    metadata: Mapping[str, object]
    timestamp_ms: int

    def to_dict(self) -> dict[str, object]:
        return {
            "trace_id": self.trace_id,
            "task_id": self.task_id,
            "category": self.category.value,
            "error_code": self.error_code,
            "message": self.message,
            "metadata": dict(self.metadata),
            "timestamp_ms": self.timestamp_ms,
        }


def create_diagnostic_trace(
    *,
    task_id: str,
    category: FailureCategory,
    error_code: str,
    message: str,
    metadata: Mapping[str, object] | None = None,
    timestamp_ms: int,
) -> DiagnosticTrace:
    """Create a bounded trace while dropping unsafe and unknown metadata."""
    if not isinstance(task_id, str) or not task_id or len(task_id) > 128:
        raise ValueError("task_id must be a non-empty string of at most 128 characters")
    if not isinstance(category, FailureCategory):
        raise ValueError("category must be a FailureCategory")
    if not isinstance(error_code, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,95}", error_code):
        raise ValueError("error_code must be a stable lowercase identifier")
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be a non-empty string")
    if isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, int) or timestamp_ms < 0:
        raise ValueError("timestamp_ms must be a non-negative integer")
    if metadata is not None and not isinstance(metadata, Mapping):
        raise ValueError("metadata must be a mapping")
    safe: dict[str, object] = {}
    for key, value in (metadata or {}).items():
        if not isinstance(key, str) or not _SAFE_KEY.fullmatch(key) or key not in _ALLOWED_METADATA:
            continue
        if isinstance(value, bool):
            safe[key] = value
        elif isinstance(value, int):
            safe[key] = max(-1_000_000_000, min(value, 1_000_000_000))
        elif isinstance(value, str):
            safe[key] = _redact(value)
    encoded = json.dumps(safe, sort_keys=True, separators=(",", ":"))
    if len(encoded) > 4096:
        raise ValueError("diagnostic metadata exceeds 4 KiB")
    return DiagnosticTrace(
        trace_id=str(uuid4()),
        task_id=task_id,
        category=category,
        error_code=error_code,
        message=_redact(message),
        metadata=MappingProxyType(safe),
        timestamp_ms=timestamp_ms,
    )

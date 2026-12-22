"""Credential-minimal, bounded diagnostic trace records."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal
from uuid import UUID

FailureCategory = Literal[
    "model_reasoning", "provider_protocol", "context_truncation", "retrieval",
    "tool_schema", "orchestration_state", "execution", "execution_safety", "validation",
]
TraceStatus = Literal["ok", "error", "cancelled", "timeout"]

_FAILURE_CATEGORIES = frozenset({
    "model_reasoning", "provider_protocol", "context_truncation", "retrieval",
    "tool_schema", "orchestration_state", "execution", "execution_safety", "validation",
})
_TRACE_STATUSES = frozenset({"ok", "error", "cancelled", "timeout"})


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    """Allowlisted telemetry; raw prompts, headers, arguments and outputs are excluded."""

    trace_id: str
    task_id: str
    stage: str
    status: TraceStatus
    elapsed_ms: int
    provider: str | None = None
    model_id: str | None = None
    protocol: str | None = None
    failure_category: FailureCategory | None = None
    tool_name: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_hit: bool | None = None
    safe_code: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.trace_id, str) or not isinstance(self.task_id, str):
            raise ValueError("trace_id and task_id must be UUID strings")
        try:
            UUID(self.trace_id)
            UUID(self.task_id)
        except ValueError as exc:
            raise ValueError("trace_id and task_id must be UUIDs") from exc

        if not isinstance(self.stage, str) or not self.stage or len(self.stage) > 80:
            raise ValueError("invalid trace stage")
        if isinstance(self.elapsed_ms, bool) or not isinstance(self.elapsed_ms, int) or self.elapsed_ms < 0:
            raise ValueError("elapsed_ms must be a non-negative integer")
        if not isinstance(self.status, str) or self.status not in _TRACE_STATUSES:
            raise ValueError("unsupported trace status")
        if self.failure_category is not None and (\n            not isinstance(self.failure_category, str)\n            or self.failure_category not in _FAILURE_CATEGORIES\n        ):
            raise ValueError("unsupported failure category")

        for value in (self.provider, self.model_id, self.protocol, self.tool_name, self.safe_code):
            if value is not None and (
                not isinstance(value, str)
                or len(value) > 200
                or any(ord(char) < 32 for char in value)
            ):
                raise ValueError("trace label contains invalid or oversized data")

        for value in (self.input_tokens, self.output_tokens):
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError("token counts must be non-negative integers")

        if self.cache_hit is not None and not isinstance(self.cache_hit, bool):
            raise ValueError("cache_hit must be a boolean")

    def to_dict(self) -> dict[str, object]:
        """Serialize only declared fields; callers must not attach raw payloads."""
        return asdict(self)

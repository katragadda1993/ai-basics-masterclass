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
        try:
            UUID(self.trace_id)
            UUID(self.task_id)
        except ValueError as exc:
            raise ValueError("trace_id and task_id must be UUIDs") from exc
        if not self.stage or len(self.stage) > 80 or self.elapsed_ms < 0:
            raise ValueError("invalid trace stage or duration")
        for value in (self.provider, self.model_id, self.protocol, self.tool_name, self.safe_code):
            if value is not None and (len(value) > 200 or any(ord(c) < 32 for c in value)):
                raise ValueError("trace label contains invalid or oversized data")
        for value in (self.input_tokens, self.output_tokens):
            if value is not None and value < 0:
                raise ValueError("token counts cannot be negative")

    def to_dict(self) -> dict[str, object]:
        """Serialize only declared fields; callers must not attach raw payloads."""
        return asdict(self)

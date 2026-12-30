"""Durable adapter for MCP invocation audit callbacks."""
from __future__ import annotations

import asyncio
import uuid
from typing import Any

from .audit_outbox import SQLiteAuditOutbox


class SQLiteAuditSink:
    """Persist audit callbacks before returning to the invocation gate.

    Callers may provide stable event_id and operation_id values when retrying
    the same audit write. These control fields are never copied into payload.
    The sink stores audit envelopes only; it cannot execute or retry the
    external MCP operation represented by an envelope.
    """

    def __init__(self, outbox: SQLiteAuditOutbox) -> None:
        self.outbox = outbox

    async def __call__(self, event: dict[str, Any]) -> None:
        if not isinstance(event, dict):
            raise ValueError("audit event must be an object")
        allowed = {
            "outcome", "server_id", "tool_name", "risk", "side_effect_status",
            "event_id", "operation_id",
        }
        if set(event) - allowed:
            raise ValueError("unsupported audit event fields")
        for key, value in event.items():
            if not isinstance(value, str) or not value or len(value) > 256:
                raise ValueError(f"invalid audit field: {key}")
        event_id = event.get("event_id") or uuid.uuid4().hex
        operation_id = event.get("operation_id") or uuid.uuid4().hex
        if event_id == operation_id:
            raise ValueError("event_id and operation_id must be distinct")
        payload = {
            "schema_version": 1,
            **{key: value for key, value in event.items()
               if key not in {"event_id", "operation_id"}},
        }
        await asyncio.to_thread(
            self.outbox.enqueue, event_id, operation_id, payload,
        )

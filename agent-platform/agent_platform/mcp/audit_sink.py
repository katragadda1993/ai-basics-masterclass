"""Durable adapter for MCP invocation audit callbacks."""
from __future__ import annotations

import asyncio
import uuid
from collections.abc import Mapping
from typing import Any

from .audit_outbox import SQLiteAuditOutbox


class SQLiteAuditSink:
    """Persist audit callbacks before returning to the invocation gate.

    The sink stores audit envelopes only. It cannot execute or retry the
    external MCP operation represented by an envelope.
    """

    def __init__(self, outbox: SQLiteAuditOutbox) -> None:
        self.outbox = outbox

    async def __call__(self, event: dict[str, Any]) -> None:
        if not isinstance(event, dict):
            raise ValueError("audit event must be an object")
        # Never persist arbitrary connector output or credential-bearing fields.
        # Invocation events are intentionally restricted to a small scalar schema.
        allowed = {
            "outcome", "server_id", "tool_name", "risk", "side_effect_status",
        }
        if set(event) - allowed:
            raise ValueError("unsupported audit event fields")
        for key, value in event.items():
            if not isinstance(value, str) or len(value) > 256:
                raise ValueError(f"invalid audit field: {key}")
        operation_id = uuid.uuid4().hex
        event_id = uuid.uuid4().hex
        await asyncio.to_thread(
            self.outbox.enqueue,
            event_id,
            operation_id,
            {"schema_version": 1, **event},
        )

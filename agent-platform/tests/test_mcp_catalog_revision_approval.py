from __future__ import annotations

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate


class Connection:
    def __init__(self):
        self.calls = []

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return {"ok": True}


def _tool(description: str) -> dict:
    return {
        "name": "write_record",
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
    }


@pytest.mark.asyncio
async def test_catalog_a_to_b_to_a_does_not_resurrect_approved_ticket(tmp_path):
    catalog = CatalogCache()
    original = [_tool("Original operation")]
    changed = [_tool("Changed operation")]
    catalog.update("local", original, risk_overrides={"write_record": "write"})
    connection = Connection()
    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "approvals.db")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "alice" if credential == "alice-session" else None,
        lambda _event: _async_noop(),
    )

    ticket = gate.prepare(
        "alice-session", "local", "write_record", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "alice")

    original_fingerprint = catalog.fingerprint("local")
    assert catalog.update(
        "local", changed, risk_overrides={"write_record": "write"}
    )
    assert catalog.update(
        "local", original, risk_overrides={"write_record": "write"}
    )
    assert catalog.fingerprint("local") != original_fingerprint

    with pytest.raises(PermissionError, match="catalog policy changed"):
        await gate.invoke(
            "alice-session",
            "local",
            "write_record",
            {"value": "approved"},
            approval_ticket=ticket,
        )

    assert connection.calls == []


async def _async_noop():
    return None

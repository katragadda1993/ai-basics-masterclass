from __future__ import annotations

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate


@pytest.mark.asyncio
async def test_connection_start_failure_spends_approval_and_never_replays_write(tmp_path):
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "write_item",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"write_item": "write"},
    )
    events: list[dict] = []
    connection_attempts = 0

    def unavailable_connection(_server_id: str):
        nonlocal connection_attempts
        connection_attempts += 1
        raise ConnectionError("mock server is offline")

    async def audit(event: dict) -> None:
        events.append(event)

    approvals = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    gate = MCPInvocationGate(
        catalog,
        approvals,
        unavailable_connection,
        lambda *_args: True,
        lambda credential: "operator-a" if credential == "session-a" else None,
        audit=audit,
    )

    ticket = gate.prepare("session-a", "local", "write_item", {"value": "once"})
    assert ticket is not None
    assert approvals.approve(ticket, "operator-a")

    with pytest.raises(ConnectionError, match="mock server is offline"):
        await gate.invoke(
            "session-a", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )

    assert connection_attempts == 1
    assert events[-2]["outcome"] == "write_authorized"
    assert events[-1] == {
        "outcome": "failed",
        "server_id": "local",
        "tool_name": "write_item",
        "risk": "write",
        "side_effect_status": "unknown",
    }

    # The remote operation may have been dispatched before a transport error
    # in real deployments. The spent ticket must never authorize a retry.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "session-a", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )
    assert connection_attempts == 1

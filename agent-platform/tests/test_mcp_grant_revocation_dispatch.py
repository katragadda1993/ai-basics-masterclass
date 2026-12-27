from __future__ import annotations

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate


class Connection:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def call_tool(self, name: str, arguments: dict[str, object]) -> dict[str, bool]:
        self.calls.append((name, arguments))
        return {"ok": True}


@pytest.mark.asyncio
async def test_grant_revoked_during_connection_lookup_blocks_transport_dispatch(tmp_path):
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "read_item",
            "inputSchema": {
                "type": "object",
                "properties": {"id": {"type": "integer"}},
                "required": ["id"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"read_item": "read"},
    )
    connection = Connection()
    grant = {"allowed": True}
    events: list[dict[str, object]] = []

    def connection_for(_server_id: str) -> Connection:
        # Simulate a concurrent administrator revoking the grant after the
        # initial authorization check but before wait_for schedules dispatch.
        grant["allowed"] = False
        return connection

    async def audit(event: dict[str, object]) -> None:
        events.append(event)

    gate = MCPInvocationGate(
        catalog=catalog,
        approvals=SQLiteApprovalStore(str(tmp_path / "approvals.db")),
        connection_for=connection_for,
        grant_check=lambda *_: grant["allowed"],
        authenticate=lambda credential: "operator" if credential == "session" else None,
        audit=audit,
    )

    with pytest.raises(PermissionError, match="revoked before transport dispatch"):
        await gate.invoke("session", "local", "read_item", {"id": 7})

    assert connection.calls == []
    assert any(event["outcome"] == "denied" for event in events)

from __future__ import annotations

import asyncio

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate


class _Connection:
    def __init__(self) -> None:
        self.calls = 0

    async def call_tool(self, name: str, arguments: dict) -> dict:
        self.calls += 1
        return {"ok": True}


def _tools() -> list[dict]:
    return [{
        "name": "update_record",
        "description": "Update one record",
        "inputSchema": {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
    }]


def _gate(catalog: CatalogCache, approvals: SQLiteApprovalStore,
          connection: _Connection) -> MCPInvocationGate:
    return MCPInvocationGate(
        catalog=catalog,
        approvals=approvals,
        connection_for=lambda server_id: connection,
        grant_check=lambda operator, server, tool, risk: True,
        authenticate=lambda credential: "operator-1" if credential == "valid" else None,
    )


@pytest.mark.asyncio
async def test_approved_write_ticket_is_rejected_after_catalog_backend_restart(tmp_path):
    catalog_db = str(tmp_path / "catalog.sqlite3")
    approval_db = str(tmp_path / "approvals.sqlite3")
    arguments = {"value": "approved"}
    first_catalog = CatalogCache(state_path=catalog_db)
    first_catalog.update("fixture", _tools(), risk_overrides={"update_record": "write"})
    approvals = SQLiteApprovalStore(approval_db)
    first_connection = _Connection()
    first_gate = _gate(first_catalog, approvals, first_connection)

    ticket = first_gate.prepare("valid", "fixture", "update_record", arguments)
    assert ticket is not None
    assert approvals.approve(ticket, "operator-1") is True

    # A new backend process reconstructs the catalog from the same shared DB.
    restarted_catalog = CatalogCache(state_path=catalog_db)
    restarted_catalog.update(
        "fixture", _tools(), risk_overrides={"update_record": "write"}
    )
    restarted_connection = _Connection()
    restarted_gate = _gate(restarted_catalog, approvals, restarted_connection)

    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await restarted_gate.invoke(
            "valid", "fixture", "update_record", arguments, approval_ticket=ticket
        )

    assert restarted_connection.calls == 0

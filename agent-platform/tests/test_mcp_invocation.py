from __future__ import annotations

import asyncio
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


def setup(tmp_path, *, grant=True, audit=None):
    catalog = CatalogCache()
    catalog.update("local", [
        {"name": "read_item", "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"], "additionalProperties": False}},
        {"name": "write_item", "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}},
    ], risk_overrides={"read_item": "read", "write_item": "write"})
    conn = Connection()
    gate = MCPInvocationGate(
        catalog, SQLiteApprovalStore(str(tmp_path / "approvals.db")),
        lambda _: conn, lambda operator, server, tool, risk: grant, audit,
    )
    return gate, conn


@pytest.mark.asyncio
async def test_read_call_requires_exact_grant_and_valid_schema(tmp_path):
    gate, conn = setup(tmp_path)
    assert await gate.invoke("alice", "local", "read_item", {"id": 1}) == {"ok": True}
    assert len(conn.calls) == 1
    with pytest.raises(ValueError, match="invalid arguments"):
        await gate.invoke("alice", "local", "read_item", {"id": "1"})
    denied, denied_conn = setup(tmp_path / "denied", grant=False)
    with pytest.raises(PermissionError, match="no grant"):
        await denied.invoke("alice", "local", "read_item", {"id": 1})
    assert denied_conn.calls == []


@pytest.mark.asyncio
async def test_write_requires_argument_bound_single_use_approval(tmp_path):
    gate, conn = setup(tmp_path)
    ticket = gate.prepare("alice", "local", "write_item", {"value": "safe"})
    assert ticket
    assert gate.approvals.approve(ticket)
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke("alice", "local", "write_item", {"value": "changed"}, approval_ticket=ticket)
    assert conn.calls == []
    ticket2 = gate.prepare("alice", "local", "write_item", {"value": "safe"})
    assert ticket2 and gate.approvals.approve(ticket2)
    assert await gate.invoke("alice", "local", "write_item", {"value": "safe"}, approval_ticket=ticket2) == {"ok": True}
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke("alice", "local", "write_item", {"value": "safe"}, approval_ticket=ticket2)
    assert len(conn.calls) == 1


@pytest.mark.asyncio
async def test_no_connection_resolution_before_authorization(tmp_path):
    gate, _ = setup(tmp_path, grant=False)
    with pytest.raises(PermissionError):
        await gate.invoke("alice", "local", "write_item", {"value": "x"})

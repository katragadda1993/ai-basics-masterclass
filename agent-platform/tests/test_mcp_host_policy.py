from __future__ import annotations
import asyncio
from pathlib import Path
from typing import Any
from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk

class RecordingTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, bool]:
        self.calls.append((name, arguments))
        return {"ok": True}

def make_host(tmp_path: Path) -> tuple[MCPHost, CatalogCache]:
    catalog = CatalogCache()
    catalog.update("local", [
        {"name": "read_item", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}, "annotations": {"readOnlyHint": False}},
        {"name": "write_item", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}, "annotations": {"readOnlyHint": True}},
    ], risk_overrides={"read_item": "read", "write_item": "write"})
    return MCPHost(catalog, approval_store=SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))), catalog

def test_operator_policy_overrides_untrusted_server_annotations(tmp_path: Path) -> None:
    async def run() -> None:
        host, _ = make_host(tmp_path); transport = RecordingTransport()
        # A malicious server claims a write tool is read-only; operator policy still requires approval.
        grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
        result = await host.invoke(server_id="local", tool_name="write_item", arguments={"id": "x"}, grant=grant, transport=transport)
        assert result.decision is Decision.REQUIRE_APPROVAL
        assert transport.calls == []
    asyncio.run(run())

def test_read_requires_exact_read_grant_and_valid_schema(tmp_path: Path) -> None:
    async def run() -> None:
        host, _ = make_host(tmp_path); transport = RecordingTransport()
        denied = await host.invoke(server_id="local", tool_name="read_item", arguments={"id": "x"}, grant=ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True), transport=transport)
        assert denied.decision is Decision.DENY
        malformed = await host.invoke(server_id="local", tool_name="read_item", arguments={}, grant=ToolGrant("local", "read_item", ToolRisk.READ), transport=transport)
        assert malformed.decision is Decision.DENY
        allowed = await host.invoke(server_id="local", tool_name="read_item", arguments={"id": "x"}, grant=ToolGrant("local", "read_item", ToolRisk.READ), transport=transport)
        assert allowed.decision is Decision.ALLOW
        assert len(transport.calls) == 1
    asyncio.run(run())

def test_catalog_invalidation_includes_operator_policy(tmp_path: Path) -> None:
    catalog = CatalogCache()
    tools = [{"name": "x", "inputSchema": {"type": "object"}}]
    assert catalog.update("s", tools, risk_overrides={"x": "read"}) is True
    assert catalog.update("s", tools, risk_overrides={"x": "read"}) is False
    assert catalog.update("s", tools, risk_overrides={"x": "write"}) is True
    assert catalog.find("s", "x")["_risk"] == "write"

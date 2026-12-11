from __future__ import annotations

from typing import Any

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk


def schema() -> dict[str, Any]:
    return {
        "name": "write_item",
        "description": "Write an item",
        "inputSchema": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
            "additionalProperties": False,
        },
    }


class FakeTransport:
    def __init__(self) -> None:
        self.calls = 0

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        return {"content": [{"type": "text", "text": "ok"}]}


@pytest.fixture
def host() -> MCPHost:
    catalog = CatalogCache()
    catalog.update("local", [schema()])
    return MCPHost(catalog)


@pytest.mark.asyncio
async def test_catalog_change_invalidates_pending_approval(host: MCPHost) -> None:
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    arguments = {"key": "value"}
    pending = await host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=grant, transport=transport,
    )
    assert pending.decision is Decision.REQUIRE_APPROVAL
    assert pending.approval_id is not None

    changed = schema()
    changed["description"] = "Changed capability definition"
    host._catalog.update("local", [changed])
    result = await host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=grant, transport=transport, approval_id=pending.approval_id,
    )

    assert result.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_risk_escalation_cannot_reuse_write_approval(host: MCPHost) -> None:
    write = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    arguments = {"key": "value"}
    pending = await host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=write, transport=transport,
    )
    assert pending.approval_id is not None

    consequential = ToolGrant(
        "local", "write_item", ToolRisk.CONSEQUENTIAL, allow_consequential=True
    )
    result = await host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=consequential, transport=transport, approval_id=pending.approval_id,
    )

    assert result.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0

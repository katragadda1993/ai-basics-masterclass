from __future__ import annotations

import asyncio
from typing import Any

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk


def tool_schema() -> dict[str, Any]:
    return {
        "name": "write_item",
        "description": "Writes one item",
        "inputSchema": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
            "additionalProperties": False,
        },
    }


class CountingTransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append({"name": name, "arguments": arguments})
        self.started.set()
        await self.release.wait()
        return {"content": [{"type": "text", "text": "ok"}]}


@pytest.mark.asyncio
async def test_concurrent_replay_of_one_approval_dispatches_at_most_once() -> None:
    catalog = CatalogCache()
    catalog.update("local", [tool_schema()])
    host = MCPHost(catalog)
    transport = CountingTransport()
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
    arguments = {"key": "original"}

    pending = await host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=grant, transport=transport,
    )
    assert pending.decision is Decision.REQUIRE_APPROVAL
    assert pending.approval_id is not None
    assert await host.approve(pending.approval_id)

    first = asyncio.create_task(host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=grant, transport=transport, approval_id=pending.approval_id,
    ))
    await transport.started.wait()
    second = await host.invoke(
        server_id="local", tool_name="write_item", arguments=arguments,
        grant=grant, transport=transport, approval_id=pending.approval_id,
    )
    transport.release.set()
    first_result = await first

    assert first_result.decision is Decision.ALLOW
    assert second.decision is Decision.REQUIRE_APPROVAL
    assert len(transport.calls) == 1


@pytest.mark.asyncio
async def test_approval_is_bound_to_exact_arguments() -> None:
    catalog = CatalogCache()
    catalog.update("local", [tool_schema()])
    host = MCPHost(catalog)
    transport = CountingTransport()
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)

    pending = await host.invoke(
        server_id="local", tool_name="write_item", arguments={"key": "reviewed"},
        grant=grant, transport=transport,
    )
    assert pending.approval_id is not None
    assert await host.approve(pending.approval_id)

    changed = await host.invoke(
        server_id="local", tool_name="write_item", arguments={"key": "different"},
        grant=grant, transport=transport, approval_id=pending.approval_id,
    )
    assert changed.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == []


@pytest.mark.asyncio
async def test_write_grant_without_write_permission_is_denied() -> None:
    catalog = CatalogCache()
    catalog.update("local", [tool_schema()])
    host = MCPHost(catalog)
    transport = CountingTransport()
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=False)

    result = await host.invoke(
        server_id="local", tool_name="write_item", arguments={"key": "x"},
        grant=grant, transport=transport,
    )
    assert result.decision is Decision.DENY
    assert transport.calls == []

from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.registry import MCPServerRegistry, ServerState
from agent_platform.mcp.sdk_client import MCPServerConfig


class FakeConnection:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def list_tools(self):
        if self.fail:
            raise RuntimeError("discovery failed")
        return [{
            "name": "list_items",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "description": "List items",
        }]


def config(server_id: str = "local") -> MCPServerConfig:
    return MCPServerConfig(server_id, "stdio", "python3", ("server.py",))


@pytest.mark.asyncio
async def test_registry_connects_discovers_and_caches_tools():
    connection = FakeConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config(), risk_overrides={"list_items": "read"})

    tools = await registry.connect("local")

    assert tools[0]["name"] == "list_items"
    assert (await registry.status("local")) is ServerState.CONNECTED
    assert registry.catalog.find("local", "list_items")["_risk"] == "read"
    await registry.disconnect("local")
    assert connection.closed
    assert (await registry.status("local")) is ServerState.DISCONNECTED


@pytest.mark.asyncio
async def test_registry_rejects_duplicate_server_ids():
    registry = MCPServerRegistry(CatalogCache(), connection_factory=lambda _: FakeConnection())
    await registry.register(config())
    with pytest.raises(ValueError, match="already registered"):
        await registry.register(config())


@pytest.mark.asyncio
async def test_disabled_server_cannot_connect():
    registry = MCPServerRegistry(CatalogCache(), connection_factory=lambda _: FakeConnection())
    await registry.register(config(), enabled=False)
    with pytest.raises(RuntimeError, match="disabled"):
        await registry.connect("local")
    assert (await registry.status("local")) is ServerState.DISABLED


@pytest.mark.asyncio
async def test_failed_discovery_closes_transport_and_marks_failed():
    connection = FakeConnection(fail=True)
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())
    with pytest.raises(RuntimeError, match="discovery failed"):
        await registry.connect("local")
    assert connection.closed
    assert (await registry.status("local")) is ServerState.FAILED


@pytest.mark.asyncio
async def test_disable_closes_connected_server():
    connection = FakeConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())
    await registry.connect("local")
    await registry.set_enabled("local", False)
    assert connection.closed
    assert (await registry.status("local")) is ServerState.DISABLED

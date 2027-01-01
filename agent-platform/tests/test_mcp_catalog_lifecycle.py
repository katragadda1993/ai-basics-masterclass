from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.registry import MCPServerRegistry
from agent_platform.mcp.sdk_client import MCPServerConfig


TOOL = {
    "name": "read_items",
    "description": "Read current items",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
}


class FakeConnection:
    def __init__(self, *, fail_discovery: bool = False) -> None:
        self.fail_discovery = fail_discovery
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def list_tools(self):
        if self.fail_discovery:
            raise ConnectionError("temporary discovery disconnect")
        return [TOOL]


def config() -> MCPServerConfig:
    return MCPServerConfig("local", "stdio", "python3", ("fixture.py",))


@pytest.mark.asyncio
async def test_disconnect_removes_cached_tools_and_reconnect_rediscovers():
    connections: list[FakeConnection] = []
    catalog = CatalogCache()

    def factory(_config):
        connection = FakeConnection()
        connections.append(connection)
        return connection

    registry = MCPServerRegistry(catalog, connection_factory=factory)
    await registry.register(config(), risk_overrides={"read_items": "read"})
    await registry.connect("local")

    assert catalog.find("local", "read_items") is not None
    await registry.disconnect("local")

    assert catalog.get("local") == []
    assert connections[0].closed is True

    await registry.connect("local")
    assert catalog.find("local", "read_items") is not None
    assert len(connections) == 2


@pytest.mark.asyncio
async def test_failed_reconnect_does_not_leave_old_tools_available():
    connections: list[FakeConnection] = []
    catalog = CatalogCache()

    def factory(_config):
        connection = FakeConnection(fail_discovery=bool(connections))
        connections.append(connection)
        return connection

    registry = MCPServerRegistry(catalog, connection_factory=factory)
    await registry.register(config(), risk_overrides={"read_items": "read"})
    await registry.connect("local")
    assert catalog.find("local", "read_items") is not None

    with pytest.raises(ConnectionError, match="temporary discovery disconnect"):
        await registry.reconnect(
            "local", max_attempts=1, base_delay=0, max_delay=0
        )

    assert catalog.get("local") == []
    assert catalog.find("local", "read_items") is None
    assert connections[0].closed is True
    assert connections[1].closed is True


@pytest.mark.asyncio
async def test_disabling_server_removes_cached_tools():
    catalog = CatalogCache()
    connection = FakeConnection()
    registry = MCPServerRegistry(
        catalog, connection_factory=lambda _config: connection
    )
    await registry.register(config(), risk_overrides={"read_items": "read"})
    await registry.connect("local")

    await registry.set_enabled("local", False)

    assert connection.closed is True
    assert catalog.get("local") == []


@pytest.mark.asyncio
async def test_failed_initial_discovery_clears_preexisting_catalog_snapshot():
    catalog = CatalogCache()
    catalog.update("local", [TOOL], risk_overrides={"read_items": "read"})
    connection = FakeConnection(fail_discovery=True)
    registry = MCPServerRegistry(
        catalog, connection_factory=lambda _config: connection
    )
    await registry.register(config(), risk_overrides={"read_items": "read"})

    with pytest.raises(ConnectionError, match="temporary discovery disconnect"):
        await registry.connect("local")

    assert connection.closed is True
    assert catalog.get("local") == []
    assert catalog.find("local", "read_items") is None

from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.registry import MCPServerRegistry
from agent_platform.mcp.sdk_client import MCPServerConfig


@pytest.mark.asyncio
async def test_reconnect_rejects_backoff_over_30_seconds_before_disconnect():
    class Connection:
        closed = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            self.closed = True

        async def list_tools(self):
            return [{"name": "read", "inputSchema": {"type": "object"}}]

    connection = Connection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(
        MCPServerConfig("local", "stdio", "python3", ("server.py",))
    )
    await registry.connect("local")

    with pytest.raises(ValueError, match="30 seconds"):
        await registry.reconnect(
            "local", base_delay=30, max_delay=30.0001
        )

    # Invalid retry policy is rejected before disturbing a healthy connection.
    assert connection.closed is False
    assert await registry.status("local") == "connected"



@pytest.mark.asyncio
async def test_reconnect_total_deadline_covers_connection_startup():
    import asyncio

    class SlowManager:
        async def __aenter__(self):
            await asyncio.sleep(1)
            return self

        async def __aexit__(self, *args):
            return None

    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: SlowManager()
    )
    await registry.register(
        MCPServerConfig("slow", "stdio", "python3", ("server.py",))
    )

    with pytest.raises(TimeoutError):
        await registry.reconnect(
            "slow", max_attempts=5, base_delay=0, max_delay=0,
            total_timeout_seconds=0.02,
        )

    # Cancellation of an in-flight startup must not leave a usable stale catalog.
    assert await registry.status("slow") == "failed"
    assert registry.catalog.get("slow") == []


@pytest.mark.asyncio
async def test_reconnect_rejects_invalid_total_deadline_before_disconnect():
    import asyncio

    class Connection:
        closed = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            self.closed = True

        async def list_tools(self):
            return [{"name": "read", "inputSchema": {"type": "object"}}]

    connection = Connection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(
        MCPServerConfig("local", "stdio", "python3", ("server.py",))
    )
    await registry.connect("local")

    with pytest.raises(ValueError, match="total_timeout_seconds"):
        await registry.reconnect("local", total_timeout_seconds=float("inf"))

    assert connection.closed is False
    assert await registry.status("local") == "connected"

from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.registry import MCPServerRegistry, ServerState
from agent_platform.mcp.sdk_client import MCPServerConfig


@pytest.mark.asyncio
async def test_reconnect_does_not_retry_non_transient_protocol_failure():
    attempts = []

    class BrokenProtocolConnection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def list_tools(self):
            raise ValueError("invalid tool schema")

    def factory(_):
        attempts.append(1)
        return BrokenProtocolConnection()

    registry = MCPServerRegistry(CatalogCache(), connection_factory=factory)
    await registry.register(MCPServerConfig("server", "stdio", "python3"))

    with pytest.raises(ValueError, match="invalid tool schema"):
        await registry.reconnect("server", max_attempts=4, base_delay=0, max_delay=0)

    assert len(attempts) == 1
    assert await registry.status("server") is ServerState.FAILED


@pytest.mark.asyncio
async def test_reconnect_can_add_provider_specific_transient_exception():
    attempts = []

    class ProviderTransportError(Exception):
        pass

    class ProviderConnection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def list_tools(self):
            attempts.append(1)
            if len(attempts) == 1:
                raise ProviderTransportError("provider connection reset")
            return [{
                "name": "read_status",
                "inputSchema": {"type": "object", "properties": {}},
            }]

    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: ProviderConnection()
    )
    await registry.register(MCPServerConfig("server", "stdio", "python3"))

    tools = await registry.reconnect(
        "server",
        max_attempts=2,
        base_delay=0,
        max_delay=0,
        retryable_errors=(ConnectionError, TimeoutError, OSError, ProviderTransportError),
    )

    assert len(attempts) == 2
    assert tools[0]["name"] == "read_status"
    assert await registry.status("server") is ServerState.CONNECTED


@pytest.mark.asyncio
@pytest.mark.parametrize("delay", [float("nan"), float("inf")])
async def test_reconnect_rejects_non_finite_backoff_delays(delay):
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: (_ for _ in ()).throw(AssertionError("factory must not run"))
    )
    await registry.register(MCPServerConfig("server", "stdio", "python3"))

    with pytest.raises(ValueError, match="reconnect delays"):
        await registry.reconnect("server", base_delay=delay, max_delay=delay)

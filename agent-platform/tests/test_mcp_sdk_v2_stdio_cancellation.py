from __future__ import annotations

import asyncio

import pytest

from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.sdk_v2_stdio import MCPv2StdioConnection


class _Client:
    def __init__(self) -> None:
        self.cancelled = asyncio.Event()
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        self.closed = True

    async def list_tools(self, *, cursor=None):
        class Result:
            tools = []
            next_cursor = None
        return Result()

    async def call_tool(self, _name, _arguments):
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled.set()
            raise


@pytest.mark.asyncio
async def test_v2_stdio_timeout_cancels_inflight_call_and_closes_client():
    client = _Client()
    connection = MCPv2StdioConnection(
        MCPServerConfig(
            server_id="local-test",
            transport="stdio",
            command="python",
            args=("-c", "pass"),
        ),
        allowed_commands=frozenset({"python"}),
        timeout_seconds=0.02,
        client_factory=lambda *_args, **_kwargs: client,
        params_factory=lambda **kwargs: kwargs,
    )

    async with connection:
        with pytest.raises(TimeoutError):
            await connection.call_tool("slow_tool", {})

        assert client.cancelled.is_set()
        assert connection._client is client

    assert client.closed
    assert connection._client is None


@pytest.mark.asyncio
async def test_v2_stdio_caller_cancellation_propagates_without_replay():
    client = _Client()
    connection = MCPv2StdioConnection(
        MCPServerConfig(
            server_id="local-test",
            transport="stdio",
            command="python",
            args=("-c", "pass"),
        ),
        allowed_commands=frozenset({"python"}),
        timeout_seconds=1,
        client_factory=lambda *_args, **_kwargs: client,
        params_factory=lambda **kwargs: kwargs,
    )

    async with connection:
        task = asyncio.create_task(connection.call_tool("slow_tool", {}))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert client.cancelled.is_set()

    assert client.closed
    # The adapter does not retry or replay a cancelled operation.
    assert connection._client is None

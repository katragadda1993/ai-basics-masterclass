from __future__ import annotations

import asyncio

import pytest

from agent_platform.mcp.sdk_v2_compat import MCPV2ClientConnection


@pytest.mark.asyncio
async def test_call_tool_propagates_cancellation_to_transport():
    started = asyncio.Event()
    transport_cancelled = asyncio.Event()

    class Client:
        async def call_tool(self, name, arguments, *, read_timeout_seconds):
            started.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                transport_cancelled.set()
                raise

    connection = MCPV2ClientConnection(object())
    connection._client = Client()
    task = asyncio.create_task(connection.call_tool("read_item", {}))
    await asyncio.wait_for(started.wait(), timeout=1)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert transport_cancelled.is_set()


@pytest.mark.asyncio
async def test_list_tools_propagates_cancellation_during_pagination():
    started = asyncio.Event()

    class Client:
        async def list_tools(self, *, cursor=None):
            started.set()
            await asyncio.Future()

    connection = MCPV2ClientConnection(object())
    connection._client = Client()
    task = asyncio.create_task(connection.list_tools())
    await asyncio.wait_for(started.wait(), timeout=1)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_context_exit_closes_client_even_when_body_was_cancelled():
    exited = False

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            nonlocal exited
            exited = True

    connection = MCPV2ClientConnection(object(), client_factory=lambda *a, **k: Client())
    await connection.__aenter__()
    try:
        await connection.__aexit__(asyncio.CancelledError, asyncio.CancelledError(), None)
    finally:
        assert exited
    assert connection._client is None


@pytest.mark.asyncio
async def test_call_tool_enforces_host_deadline_for_uncooperative_transport():
    started = asyncio.Event()
    cancelled = asyncio.Event()

    class Client:
        async def call_tool(self, name, arguments, *, read_timeout_seconds):
            started.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                cancelled.set()
                raise

    connection = MCPV2ClientConnection(object(), timeout_seconds=0.02)
    connection._client = Client()

    with pytest.raises(TimeoutError):
        await connection.call_tool("slow_read", {})

    assert started.is_set()
    assert cancelled.is_set()

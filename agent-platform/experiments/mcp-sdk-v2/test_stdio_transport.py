"""Real subprocess/stdio transport contracts for the official MCP Python SDK v2.

Run in the isolated v2 environment:
    uv run pytest -q test_stdio_transport.py

These tests launch a local child process only. They never access external
services or use credentials.
"""
from __future__ import annotations

import asyncio
import os
import sys

import pytest

from mcp import Client, StdioServerParameters


SERVER_SOURCE = r'''
import asyncio
import os
from mcp.server import MCPServer

mcp = MCPServer("agent-platform-stdio-fixture")

@mcp.tool()
def echo(value: str) -> str:
    """Return a value through the real stdio transport."""
    return value

@mcp.tool()
async def wait_forever() -> str:
    """Wait until the host cancels this request."""
    await asyncio.Event().wait()
    return "unexpected completion"

@mcp.tool()
def crash_process() -> str:
    """Terminate the fixture process without an MCP response."""
    os._exit(23)

if __name__ == "__main__":
    mcp.run()
'''


def _target() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-u", "-c", SERVER_SOURCE],
    )


@pytest.mark.asyncio
async def test_stdio_subprocess_discovers_schema_and_calls_tool():
    async with Client(_target(), read_timeout_seconds=5) as client:
        listing = await client.list_tools()
        tools = {tool.name: tool for tool in listing.tools}
        assert set(tools) == {"echo", "wait_forever", "crash_process"}
        assert tools["echo"].input_schema["properties"]["value"]["type"] == "string"

        result = await client.call_tool(
            "echo", {"value": "stdio-contract-ok"}, read_timeout_seconds=5
        )
        assert result.is_error is not True
        assert result.structured_content == {"result": "stdio-contract-ok"}


@pytest.mark.asyncio
async def test_stdio_subprocess_propagates_cancellation_and_closes_cleanly():
    async with Client(_target(), read_timeout_seconds=10) as client:
        task = asyncio.create_task(
            client.call_tool("wait_forever", {}, read_timeout_seconds=10)
        )
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


@pytest.mark.asyncio
async def test_stdio_subprocess_context_exit_is_repeatable():
    # A fresh Client must be able to launch after the previous child has exited.
    for _ in range(2):
        async with Client(_target(), read_timeout_seconds=5) as client:
            result = await client.call_tool("echo", {"value": "reopen"})
            assert result.structured_content == {"result": "reopen"}


@pytest.mark.asyncio
async def test_abrupt_child_exit_is_observed_and_fresh_client_recovers():
    # The fixture exits without sending a result or performing MCP shutdown.
    # The host must observe failure within a deadline, never a success.
    async with Client(_target(), read_timeout_seconds=2) as client:
        try:
            result = await asyncio.wait_for(
                client.call_tool("crash_process", {}, read_timeout_seconds=2),
                timeout=3,
            )
        except Exception:
            # EOF/transport errors are valid SDK representations of peer death.
            pass
        else:
            assert result.is_error is True

    # Recovery is a fresh subprocess. The interrupted request is not replayed.
    async with Client(_target(), read_timeout_seconds=5) as recovered:
        result = await recovered.call_tool("echo", {"value": "recovered"})
        assert result.is_error is not True
        assert result.structured_content == {"result": "recovered"}


@pytest.mark.asyncio
async def test_cancelled_request_does_not_block_fresh_client_recovery():
    # Cancellation is local to the interrupted client. A new client must be
    # able to start and complete an independent request without replaying it.
    async with Client(_target(), read_timeout_seconds=5) as client:
        task = asyncio.create_task(
            client.call_tool("wait_forever", {}, read_timeout_seconds=5)
        )
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    async with Client(_target(), read_timeout_seconds=5) as recovered:
        result = await recovered.call_tool("echo", {"value": "after-cancel"})
        assert result.is_error is not True
        assert result.structured_content == {"result": "after-cancel"}

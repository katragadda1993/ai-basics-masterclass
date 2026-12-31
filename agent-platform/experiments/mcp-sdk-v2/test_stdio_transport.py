"""Real subprocess/stdio transport contracts for the official MCP Python SDK v2.

Run in the isolated v2 environment:
    uv run pytest -q test_stdio_transport.py

These tests launch a local child process only. They never access external
services or use credentials.
"""
from __future__ import annotations

import asyncio
import sys

import pytest

from mcp import Client, StdioServerParameters


SERVER_SOURCE = r'''
import asyncio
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
        assert set(tools) == {"echo", "wait_forever"}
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

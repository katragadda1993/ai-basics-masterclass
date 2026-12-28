from __future__ import annotations

import sys
from pathlib import Path

import pytest

from agent_platform.mcp.registry import MCPServerRegistry, ServerState
from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.stdio_factory import AllowlistedStdioConnectionFactory
from agent_platform.mcp.catalog import CatalogCache


@pytest.mark.asyncio
async def test_real_stdio_server_discovery_call_and_shutdown(tmp_path: Path) -> None:
    """Exercise the official SDK over a real child process, not a mocked transport."""
    server = tmp_path / "mock_server.py"
    server.write_text(
        "from mcp.server.fastmcp import FastMCP\n"
        "mcp = FastMCP('local acceptance fixture')\n"
        "@mcp.tool()\n"
        "def add(left: int, right: int) -> int:\n"
        "    return left + right\n"
        "mcp.run(transport='stdio')\n",
        encoding="utf-8",
    )
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=tmp_path,
        timeout_seconds=10,
    )
    registry = MCPServerRegistry(CatalogCache(), connection_factory=factory)
    config = MCPServerConfig(
        server_id="local-acceptance",
        transport="stdio",
        command=sys.executable,
        args=(str(server),),
    )

    await registry.register(config)
    tools = await registry.connect("local-acceptance")
    assert [tool.name for tool in tools] == ["add"]
    assert await registry.status("local-acceptance") is ServerState.CONNECTED

    connection = registry._entry("local-acceptance").connection
    assert connection is not None
    result = await connection.call_tool("add", {"left": 19, "right": 23})
    assert result.isError is False
    assert any(getattr(item, "text", None) == "42" for item in result.content)

    await registry.close()
    assert await registry.status("local-acceptance") is ServerState.DISCONNECTED


@pytest.mark.asyncio
async def test_stdio_registry_can_reconnect_after_server_shutdown(tmp_path: Path) -> None:
    """A clean disconnect must permit a fresh child process and catalog discovery."""
    server = tmp_path / "reconnect_server.py"
    server.write_text(
        "from mcp.server.fastmcp import FastMCP\n"
        "mcp = FastMCP('reconnect fixture')\n"
        "@mcp.tool()\n"
        "def ping() -> str:\n"
        "    return 'pong'\n"
        "mcp.run(transport='stdio')\n",
        encoding="utf-8",
    )
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=tmp_path,
        timeout_seconds=10,
    )
    registry = MCPServerRegistry(CatalogCache(), connection_factory=factory)
    await registry.register(MCPServerConfig(
        server_id="reconnect",
        transport="stdio",
        command=sys.executable,
        args=(str(server),),
    ))

    first = await registry.connect("reconnect")
    assert [tool.name for tool in first] == ["ping"]
    await registry.disconnect("reconnect")
    second = await registry.connect("reconnect")
    assert [tool.name for tool in second] == ["ping"]
    await registry.close()

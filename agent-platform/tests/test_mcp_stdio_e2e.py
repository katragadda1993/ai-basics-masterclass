from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.registry import MCPServerRegistry, ServerState
from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.stdio_factory import AllowlistedStdioConnectionFactory


@pytest.mark.asyncio
async def test_real_stdio_server_discovery_call_and_shutdown(tmp_path: Path) -> None:
    """Exercise the official SDK over a real child process, not a mocked transport."""
    server = tmp_path / "mock_server.py"
    server.write_text(
        "from mcp.server.fastmcp import FastMCP\n"
        "mcp = FastMCP('local acceptance fixture')\n"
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
    config = MCPServerConfig(
        server_id="local-acceptance",
        transport="stdio",
        command=sys.executable,
        args=(str(server),),
    )

    await registry.register(config)
    tools = await registry.connect("local-acceptance")
    assert [tool.name for tool in tools] == ["ping"]
    assert await registry.status("local-acceptance") is ServerState.CONNECTED

    connection = registry._entry("local-acceptance").connection
    assert connection is not None
    result = await connection.call_tool("ping", {})
    assert result.isError is False
    assert any(getattr(item, "text", None) == "pong" for item in result.content)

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
    await registry.register(
        MCPServerConfig(
            server_id="reconnect",
            transport="stdio",
            command=sys.executable,
            args=(str(server),),
        )
    )

    first = await registry.connect("reconnect")
    assert [tool.name for tool in first] == ["ping"]
    await registry.disconnect("reconnect")
    second = await registry.connect("reconnect")
    assert [tool.name for tool in second] == ["ping"]
    await registry.close()


@pytest.mark.asyncio
async def test_stdio_call_cancellation_does_not_leak_the_connection(tmp_path: Path) -> None:
    """Cancellation must propagate and leave the transport closable and reusable."""
    server = tmp_path / "cancel_server.py"
    server.write_text(
        "import asyncio\n"
        "from mcp.server.fastmcp import FastMCP\n"
        "mcp = FastMCP('cancellation fixture')\n"
        "@mcp.tool()\n"
        "async def wait_forever() -> str:\n"
        "    await asyncio.sleep(30)\n"
        "    return 'unexpected'\n"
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
    await registry.register(
        MCPServerConfig(
            server_id="cancel-acceptance",
            transport="stdio",
            command=sys.executable,
            args=(str(server),),
        )
    )
    await registry.connect("cancel-acceptance")
    connection = registry._entry("cancel-acceptance").connection
    assert connection is not None

    pending = asyncio.create_task(
        connection.call_tool("wait_forever", {})
    )
    await asyncio.sleep(0.1)
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending

    result = await connection.call_tool("ping", {})
    assert result.isError is False
    assert any(getattr(item, "text", None) == "pong" for item in result.content)
    await registry.close()


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf"), True, 301, "10"])
def test_stdio_factory_rejects_invalid_timeout_at_construction(tmp_path: Path, timeout) -> None:
    with pytest.raises(ValueError, match="timeout must be a finite number"):
        AllowlistedStdioConnectionFactory(
            allowed_commands=frozenset({sys.executable}),
            workspace_root=tmp_path,
            timeout_seconds=timeout,
        )


@pytest.mark.parametrize("timeout", [float("nan"), float("inf"), True, "10"])
def test_stdio_connection_rejects_non_finite_or_non_numeric_timeout(tmp_path: Path, timeout) -> None:
    with pytest.raises(ValueError, match="timeout must be a finite number"):
        from agent_platform.mcp.sdk_client import MCPConnection
        MCPConnection(
            MCPServerConfig(
                server_id="invalid-timeout",
                transport="stdio",
                command=sys.executable,
                args=(),
                workspace_root=str(tmp_path),
            ),
            allowed_commands=frozenset({sys.executable}),
            timeout_seconds=timeout,
        )



def test_stdio_factory_rejects_executable_replaced_after_allowlisting(tmp_path: Path) -> None:
    """Atomic path replacement must not silently change the trusted executable."""
    executable = tmp_path / "trusted-server"
    replacement = tmp_path / "replacement"
    executable.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
    replacement.write_text("#!/bin/sh\\nexit 1\\n", encoding="utf-8")
    executable.chmod(0o755)
    replacement.chmod(0o755)

    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({str(executable)}),
        workspace_root=tmp_path,
        timeout_seconds=10,
    )
    os.replace(replacement, executable)

    with pytest.raises(ValueError, match="changed after policy initialization"):
        factory(
            MCPServerConfig(
                server_id="replaced-executable",
                transport="stdio",
                command=str(executable),
            )
        )

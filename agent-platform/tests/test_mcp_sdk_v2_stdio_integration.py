from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.sdk_v2_stdio import MCPv2StdioConnection


@pytest.mark.asyncio
async def test_sdk_v2_real_stdio_server_discovery_and_invocation(tmp_path: Path):
    """Exercise the adapter against a real SDK v2 subprocess, not a fake client."""
    try:
        from mcp import Client, StdioServerParameters
    except ImportError:
        pytest.skip("install mcp==2.4.1 in an isolated environment to run SDK v2 integration")

    import mcp

    version = getattr(mcp, "__version__", None)
    if version is not None and not str(version).startswith("2."):
        pytest.skip("this integration test requires MCP Python SDK v2")

    fixture = Path(__file__).parent / "fixtures" / "mcp_v2_stdio_server.py"
    connection = MCPv2StdioConnection(
        MCPServerConfig(
            "real-stdio-fixture", "stdio", sys.executable, (str(fixture),),
            str(tmp_path), str(tmp_path),
        ),
        allowed_commands=frozenset({sys.executable}),
        timeout_seconds=10,
        client_factory=Client,
        params_factory=StdioServerParameters,
    )

    async with connection:
        assert connection.protocol_version == "2026-07-28"
        assert connection.server_info.name == "agent-platform-stdio-fixture"
        assert connection.server_capabilities.tools is not None
        tools = await connection.list_tools()
        add_tool = next(tool for tool in tools if tool["name"] == "add")
        assert add_tool["inputSchema"]["type"] == "object"
        result = await connection.call_tool("add", {"left": 19, "right": 23})
        assert result.is_error is not True
        assert any(getattr(block, "text", "") == "42" for block in result.content)


@pytest.mark.asyncio
async def test_sdk_v2_real_stdio_timeout_then_reconnect(tmp_path: Path):
    """A timed-out request must not prevent a clean transport restart."""
    try:
        from mcp import Client, StdioServerParameters
    except ImportError:
        pytest.skip("install mcp==2.4.1 in an isolated environment to run SDK v2 integration")

    import mcp

    version = getattr(mcp, "__version__", None)
    if version is not None and not str(version).startswith("2."):
        pytest.skip("this integration test requires MCP Python SDK v2")

    fixture = Path(__file__).parent / "fixtures" / "mcp_v2_stdio_server.py"
    connection = MCPv2StdioConnection(
        MCPServerConfig(
            "real-stdio-timeout-fixture", "stdio", sys.executable, (str(fixture),),
            str(tmp_path), str(tmp_path),
        ),
        allowed_commands=frozenset({sys.executable}),
        timeout_seconds=5,
        client_factory=Client,
        params_factory=StdioServerParameters,
    )

    async with connection:
        connection.timeout_seconds = 0.05
        with pytest.raises(TimeoutError):
            await connection.call_tool("wait_a_bit", {"delay_seconds": 0.5})

    connection.timeout_seconds = 5
    async with connection:
        result = await connection.call_tool("add", {"left": 20, "right": 22})
        assert result.is_error is not True
        assert any(getattr(block, "text", "") == "42" for block in result.content)


@pytest.mark.asyncio
async def test_sdk_v2_real_stdio_caller_cancellation_then_reconnect(tmp_path: Path):
    """Caller cancellation must propagate and a fresh connection must remain usable."""
    try:
        from mcp import Client, StdioServerParameters
    except ImportError:
        pytest.skip("install mcp==2.4.1 in an isolated environment to run SDK v2 integration")

    import mcp

    version = getattr(mcp, "__version__", None)
    if version is not None and not str(version).startswith("2."):
        pytest.skip("this integration test requires MCP Python SDK v2")

    fixture = Path(__file__).parent / "fixtures" / "mcp_v2_stdio_server.py"
    connection = MCPv2StdioConnection(
        MCPServerConfig(
            "real-stdio-cancel-fixture", "stdio", sys.executable, (str(fixture),),
            str(tmp_path), str(tmp_path),
        ),
        allowed_commands=frozenset({sys.executable}),
        timeout_seconds=5,
        client_factory=Client,
        params_factory=StdioServerParameters,
    )

    marker = tmp_path / "request-started"
    async with connection:
        request = asyncio.create_task(
            connection.call_tool(
                "wait_a_bit",
                {"delay_seconds": 2.0, "started_marker": str(marker)},
            )
        )
        # Synchronize on evidence from inside the server tool. A fixed sleep
        # can cancel before the request reaches the server and produce a
        # false-positive cancellation test.
        for _ in range(200):
            if marker.exists():
                break
            await asyncio.sleep(0.01)
        assert marker.exists(), "fixture never entered the tool handler"
        assert marker.read_text(encoding="utf-8") == "started"
        request.cancel()
        with pytest.raises(asyncio.CancelledError):
            await request

    # Do not replay the interrupted request. Start a fresh session and issue
    # an independent read-like calculation to prove lifecycle recovery.
    async with connection:
        result = await connection.call_tool("add", {"left": 18, "right": 24})
        assert result.is_error is not True
        assert any(getattr(block, "text", "") == "42" for block in result.content)

from __future__ import annotations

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
            "real-stdio-fixture",
            "stdio",
            sys.executable,
            (str(fixture),),
            str(tmp_path),
            str(tmp_path),
        ),
        allowed_commands=frozenset({sys.executable}),
        timeout_seconds=10,
        client_factory=Client,
        params_factory=StdioServerParameters,
    )

    async with connection:
        # The SDK negotiates the current protocol automatically; assert the
        # subprocess did not silently fall back to a legacy/mock transport.
        assert connection._client.protocol_version == "2026-07-28"
        assert connection._client.server_info.name == "agent-platform-stdio-fixture"
        assert connection._client.server_capabilities.tools is not None
        tools = await connection.list_tools()
        add_tool = next(tool for tool in tools if tool["name"] == "add")
        assert add_tool["inputSchema"]["type"] == "object"
        result = await connection.call_tool("add", {"left": 19, "right": 23})
        assert result.is_error is not True
        assert any(getattr(block, "text", "") == "42" for block in result.content)

"""Real in-process interoperability test for the official MCP Python SDK v2.

This test is intentionally optional while production remains pinned to SDK v1.
Run it in a dedicated environment with: pip install "mcp==2.4.1" pytest pytest-asyncio
"""
from __future__ import annotations

import importlib

import pytest

from agent_platform.mcp.sdk_v2_compat import MCPV2ClientConnection


def _sdk_v2_types():
    mcp = importlib.import_module("mcp")
    server_module = importlib.import_module("mcp.server")
    client = getattr(mcp, "Client", None)
    server_type = getattr(server_module, "MCPServer", None)
    if client is None or server_type is None:
        pytest.skip("official MCP Python SDK v2 is not installed in this test environment")
    return server_type


@pytest.mark.asyncio
async def test_official_sdk_v2_in_process_discovery_and_tool_call():
    server_type = _sdk_v2_types()
    server = server_type("agent-platform-contract-test")

    @server.tool()
    def echo_text(message: str) -> str:
        """Return the supplied text unchanged."""
        return message

    adapter = MCPV2ClientConnection(server, timeout_seconds=5)
    async with adapter:
        tools = await adapter.list_tools()
        assert [tool.name for tool in tools] == ["echo_text"]
        result = await adapter.call_tool("echo_text", {"message": "contract-ok"})

    text_parts = [
        item.text for item in getattr(result, "content", [])
        if getattr(item, "type", None) == "text"
    ]
    assert "contract-ok" in text_parts

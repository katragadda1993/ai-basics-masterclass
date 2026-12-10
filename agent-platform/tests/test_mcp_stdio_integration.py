from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig


async def exercise_stdio_server(workspace: Path) -> None:
    fixture = Path(__file__).parent / "fixtures" / "mock_mcp_server.py"
    config = MCPServerConfig(
        server_id="mock-local",
        transport="stdio",
        command=sys.executable,
        args=(str(fixture),),
        cwd=str(workspace),
        workspace_root=str(workspace),
    )
    async with MCPConnection(
        config,
        allowed_commands=frozenset({sys.executable}),
        timeout_seconds=10,
    ) as connection:
        tools = await connection.list_tools()
        assert any(tool["name"] == "add_numbers" for tool in tools)
        result = await connection.call_tool("add_numbers", {"left": 19, "right": 23})
        assert result["isError"] is False
        assert result["structuredContent"]["result"] == 42
        resources = await connection.list_resources()
        assert any(str(resource.uri) == "test://status" for resource in resources)
        prompts = await connection.list_prompts()
        assert any(prompt.name == "summarize" for prompt in prompts)


def test_real_stdio_transport_discovers_and_invokes_mock_server(tmp_path: Path) -> None:
    asyncio.run(exercise_stdio_server(tmp_path))

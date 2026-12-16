from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig


def test_github_contract_fixture_discovery_and_read_only_calls(tmp_path: Path) -> None:
    async def exercise() -> None:
        fixture = Path(__file__).parent / "fixtures" / "mock_github_mcp_server.py"
        config = MCPServerConfig(
            server_id="github-contract",
            transport="stdio",
            command=sys.executable,
            args=(str(fixture),),
            cwd=str(tmp_path),
            workspace_root=str(tmp_path),
        )
        async with MCPConnection(
            config,
            allowed_commands=frozenset({sys.executable}),
            timeout_seconds=10,
        ) as connection:
            tools = await connection.list_tools()
            names = {tool["name"] for tool in tools}
            assert {"get_repository", "list_issues", "create_issue"} <= names

            repository = await connection.call_tool(
                "get_repository", {"owner": "example", "name": "sample"}
            )
            assert repository["isError"] is False
            assert repository["structuredContent"]["result"]["full_name"] == "example/sample"

            issues = await connection.call_tool(
                "list_issues", {"owner": "example", "name": "sample", "state": "open"}
            )
            assert issues["isError"] is False
            assert issues["structuredContent"]["result"][0]["number"] == "7"

    asyncio.run(exercise())

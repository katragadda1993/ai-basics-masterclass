from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig


def test_stdio_tool_call_obeys_client_deadline(tmp_path: Path) -> None:
    fixture = Path(__file__).parent / "fixtures" / "mock_mcp_server.py"
    config = MCPServerConfig(
        server_id="mock-timeout",
        transport="stdio",
        command=sys.executable,
        args=(str(fixture),),
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
    )

    async def exercise() -> None:
        async with MCPConnection(
            config,
            allowed_commands=frozenset({sys.executable}),
            timeout_seconds=1,
        ) as connection:
            with pytest.raises(TimeoutError):
                await connection.call_tool("wait_for_timeout", {})

    asyncio.run(exercise())



def test_connection_can_be_recreated_after_disconnect(tmp_path: Path) -> None:
    fixture = Path(__file__).parent / "fixtures" / "mock_mcp_server.py"
    config = MCPServerConfig(
        server_id="mock-reconnect",
        transport="stdio",
        command=sys.executable,
        args=(str(fixture),),
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
    )

    async def exercise() -> None:
        for _ in range(2):
            async with MCPConnection(
                config,
                allowed_commands=frozenset({sys.executable}),
                timeout_seconds=5,
            ) as connection:
                result = await connection.call_tool(
                    "add_numbers", {"left": 20, "right": 22}
                )
                assert result["structuredContent"]["result"] == 42

    asyncio.run(exercise())

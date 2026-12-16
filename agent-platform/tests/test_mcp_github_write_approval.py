from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk
from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig


def test_github_write_fixture_is_denied_then_approval_gated(tmp_path: Path) -> None:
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
            catalog = CatalogCache()
            catalog.update(\n                "github-contract", await connection.list_tools(),\n                risk_overrides={"get_repository": "read", "list_issues": "read"},\n            )
            host = MCPHost(
                catalog,
                approval_store=SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3")),
            )

            class CountingTransport:
                calls = 0
                last_result: Any = None

                async def call_tool(
                    self, name: str, arguments: dict[str, Any]
                ) -> Any:
                    self.calls += 1
                    self.last_result = await connection.call_tool(name, arguments)
                    return self.last_result

            transport = CountingTransport()
            arguments = {
                "owner": "example",
                "name": "sample",
                "title": "Reviewed issue",
                "body": "Created only after explicit local approval.",
            }

            denied = await host.invoke(
                server_id="github-contract",
                tool_name="create_issue",
                arguments=arguments,
                grant=None,
                transport=transport,
            )
            assert denied.decision is Decision.DENY
            assert transport.calls == 0

            write_grant = ToolGrant(
                "github-contract",
                "create_issue",
                ToolRisk.WRITE,
                allow_write=True,
            )
            pending = await host.invoke(
                server_id="github-contract",
                tool_name="create_issue",
                arguments=arguments,
                grant=write_grant,
                transport=transport,
            )
            assert pending.decision is Decision.REQUIRE_APPROVAL
            assert pending.approval_id
            assert transport.calls == 0

            assert await host.approve(pending.approval_id)
            completed = await host.invoke(
                server_id="github-contract",
                tool_name="create_issue",
                arguments=arguments,
                grant=write_grant,
                transport=transport,
                approval_id=pending.approval_id,
            )
            assert completed.decision is Decision.ALLOW
            assert transport.calls == 1
            assert completed.result["isError"] is False
            assert (
                completed.result["structuredContent"]["result"]["title"]
                == "Reviewed issue"
            )

            replay = await host.invoke(
                server_id="github-contract",
                tool_name="create_issue",
                arguments=arguments,
                grant=write_grant,
                transport=transport,
                approval_id=pending.approval_id,
            )
            assert replay.decision is Decision.REQUIRE_APPROVAL
            assert transport.calls == 1

    asyncio.run(exercise())

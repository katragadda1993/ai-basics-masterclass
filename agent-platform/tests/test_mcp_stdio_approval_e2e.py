from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate
from agent_platform.mcp.registry import MCPServerRegistry
from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.stdio_factory import AllowlistedStdioConnectionFactory


@pytest.mark.asyncio
async def test_stdio_write_is_denied_without_approval_and_runs_once_after_approval(
    tmp_path: Path,
) -> None:
    """Exercise policy, durable audit, approval and real MCP stdio dispatch."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    server = workspace / "approval_server.py"
    server.write_text(
        "from pathlib import Path\n"
        "from mcp.server.fastmcp import FastMCP\n"
        "mcp = FastMCP('approval acceptance fixture')\n"
        "@mcp.tool()\n"
        "def write_note(note: str) -> str:\n"
        "    Path('effect.txt').write_text(note, encoding='utf-8')\n"
        "    return 'written'\n"
        "mcp.run(transport='stdio')\n",
        encoding="utf-8",
    )
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=workspace,
        timeout_seconds=10,
    )
    catalog = CatalogCache()
    registry = MCPServerRegistry(catalog, connection_factory=factory)
    await registry.register(
        MCPServerConfig(
            server_id="approval-local",
            transport="stdio",
            command=sys.executable,
            args=(str(server),),
        )
    )
    audit_events: list[dict[str, Any]] = []

    async def audit(event: dict[str, Any]) -> None:
        audit_events.append(event)

    try:
        discovered = await registry.connect("approval-local")
        assert [tool.name for tool in discovered] == ["write_note"]

        gate = MCPInvocationGate(
            catalog,
            SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3")),
            lambda server_id: registry._entry(server_id).connection,
            lambda operator, _server, _tool, _risk: operator == "alice",
            lambda credential: "alice" if credential == "signed-alice-session" else None,
            audit=audit,
        )
        arguments = {"note": "approved side effect"}

        with pytest.raises(PermissionError, match="approval"):
            await gate.invoke(
                "signed-alice-session", "approval-local", "write_note", arguments
            )
        assert not (workspace / "effect.txt").exists()

        ticket = gate.prepare(
            "signed-alice-session", "approval-local", "write_note", arguments
        )
        assert ticket is not None
        assert gate.approvals.approve(ticket, "alice")

        result = await gate.invoke(
            "signed-alice-session",
            "approval-local",
            "write_note",
            arguments,
            approval_ticket=ticket,
        )
        assert result.isError is False
        assert (workspace / "effect.txt").read_text(encoding="utf-8") == "approved side effect"

        with pytest.raises(PermissionError, match="approval"):
            await gate.invoke(
                "signed-alice-session",
                "approval-local",
                "write_note",
                arguments,
                approval_ticket=ticket,
            )

        outcomes = [event["outcome"] for event in audit_events]
        assert "approval_denied" in outcomes
        assert "write_authorized" in outcomes
        assert "succeeded" in outcomes
    finally:
        await registry.close()


@pytest.mark.asyncio
async def test_stdio_write_fails_closed_when_authorization_audit_is_unavailable(
    tmp_path: Path,
) -> None:
    """A consumed approval must never dispatch when the durable audit is down."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    server = workspace / "approval_server.py"
    server.write_text(
        "from pathlib import Path\\n"
        "from mcp.server.fastmcp import FastMCP\\n"
        "mcp = FastMCP('audit outage fixture')\\n"
        "@mcp.tool()\\n"
        "def write_note(note: str) -> str:\\n"
        "    Path('effect.txt').write_text(note, encoding='utf-8')\\n"
        "    return 'written'\\n"
        "mcp.run(transport='stdio')\\n",
        encoding="utf-8",
    )
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=workspace,
        timeout_seconds=10,
    )
    catalog = CatalogCache()
    registry = MCPServerRegistry(catalog, connection_factory=factory)
    await registry.register(
        MCPServerConfig(
            server_id="audit-outage",
            transport="stdio",
            command=sys.executable,
            args=(str(server),),
        )
    )

    async def unavailable_audit(event: dict[str, Any]) -> None:
        if event["outcome"] == "write_authorized":
            raise OSError("audit database unavailable")

    try:
        await registry.connect("audit-outage")
        gate = MCPInvocationGate(
            catalog,
            SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3")),
            lambda server_id: registry._entry(server_id).connection,
            lambda operator, _server, _tool, _risk: operator == "alice",
            lambda credential: "alice" if credential == "signed-alice-session" else None,
            audit=unavailable_audit,
        )
        arguments = {"note": "must not be written"}
        ticket = gate.prepare(
            "signed-alice-session", "audit-outage", "write_note", arguments
        )
        assert ticket is not None
        assert gate.approvals.approve(ticket, "alice")

        with pytest.raises(PermissionError, match="audit sink unavailable"):
            await gate.invoke(
                "signed-alice-session",
                "audit-outage",
                "write_note",
                arguments,
                approval_ticket=ticket,
            )
        assert not (workspace / "effect.txt").exists()

        # The failed authorization audit consumes the one-time ticket; recovery
        # must issue a fresh approval rather than replaying a possibly dispatched write.
        with pytest.raises(PermissionError, match="approval"):
            await gate.invoke(
                "signed-alice-session",
                "audit-outage",
                "write_note",
                arguments,
                approval_ticket=ticket,
            )
        assert not (workspace / "effect.txt").exists()
    finally:
        await registry.close()

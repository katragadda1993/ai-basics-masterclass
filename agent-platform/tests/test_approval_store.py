from __future__ import annotations

import asyncio
import sqlite3
import time
from pathlib import Path
from typing import Any

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk


class RecordingTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        self.calls.append((name, arguments))
        return {"content": [{"type": "text", "text": "ok"}]}


def setup_host(path: Path) -> tuple[MCPHost, ToolGrant, RecordingTransport]:
    catalog = CatalogCache()
    catalog.update("local-test", [{
        "name": "write_note",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
    }])
    host = MCPHost(catalog, approval_store=SQLiteApprovalStore(str(path)))
    grant = ToolGrant(
        server_id="local-test",
        tool_name="write_note",
        risk=ToolRisk.WRITE,
        allow_write=True,
    )
    return host, grant, RecordingTransport()


def test_ticket_survives_host_restart_and_is_consumed_once(tmp_path: Path) -> None:
    async def scenario() -> None:
        database = tmp_path / "approvals.sqlite3"
        first, grant, transport = setup_host(database)
        request = {"text": "approved"}
        pending = await first.invoke(
            server_id="local-test", tool_name="write_note", arguments=request,
            grant=grant, transport=transport,
        )
        assert pending.decision is Decision.REQUIRE_APPROVAL
        assert pending.approval_id

        restarted, _, _ = setup_host(database)
        completed = await restarted.invoke(
            server_id="local-test", tool_name="write_note", arguments=request,
            grant=grant, transport=transport, approval_id=pending.approval_id,
        )
        assert completed.decision is Decision.ALLOW
        assert len(transport.calls) == 1

        replay = await first.invoke(
            server_id="local-test", tool_name="write_note", arguments=request,
            grant=grant, transport=transport, approval_id=pending.approval_id,
        )
        assert replay.decision is Decision.REQUIRE_APPROVAL
        assert len(transport.calls) == 1

    asyncio.run(scenario())


def test_ticket_is_bound_to_exact_arguments_and_consumed_on_mismatch(tmp_path: Path) -> None:
    async def scenario() -> None:
        host, grant, transport = setup_host(tmp_path / "approvals.sqlite3")
        pending = await host.invoke(
            server_id="local-test", tool_name="write_note", arguments={"text": "A"},
            grant=grant, transport=transport,
        )
        assert pending.approval_id
        denied = await host.invoke(
            server_id="local-test", tool_name="write_note", arguments={"text": "B"},
            grant=grant, transport=transport, approval_id=pending.approval_id,
        )
        assert denied.decision is Decision.REQUIRE_APPROVAL
        replay = await host.invoke(
            server_id="local-test", tool_name="write_note", arguments={"text": "A"},
            grant=grant, transport=transport, approval_id=pending.approval_id,
        )
        assert replay.decision is Decision.REQUIRE_APPROVAL
        assert transport.calls == []

    asyncio.run(scenario())


def test_concurrent_consumption_dispatches_at_most_once(tmp_path: Path) -> None:
    async def scenario() -> None:
        host, grant, transport = setup_host(tmp_path / "approvals.sqlite3")
        pending = await host.invoke(
            server_id="local-test", tool_name="write_note", arguments={"text": "once"},
            grant=grant, transport=transport,
        )
        assert pending.approval_id
        # Separate host instances model independent workers and SQLite connections.
        workers = [setup_host(tmp_path / "approvals.sqlite3")[0] for _ in range(8)]
        calls = await asyncio.gather(*[
            worker.invoke(
                server_id="local-test", tool_name="write_note", arguments={"text": "once"},
                grant=grant, transport=transport, approval_id=pending.approval_id,
            )
            for worker in workers
        ])
        assert sum(result.decision is Decision.ALLOW for result in calls) == 1
        assert len(transport.calls) == 1

    asyncio.run(scenario())


def test_database_stores_only_ticket_hash(tmp_path: Path) -> None:
    async def scenario() -> None:
        database = tmp_path / "approvals.sqlite3"
        host, grant, _ = setup_host(database)
        pending = await host.invoke(
            server_id="local-test", tool_name="write_note", arguments={"text": "private"},
            grant=grant, transport=RecordingTransport(),
        )
        assert pending.approval_id
        with sqlite3.connect(database) as connection:
            stored = connection.execute(
                "SELECT ticket_hash, request_digest FROM mcp_approvals"
            ).fetchone()
        assert stored is not None
        assert pending.approval_id not in stored[0]
        assert len(stored[0]) == 64
        assert (database.stat().st_mode & 0o777) == 0o600

    asyncio.run(scenario())


def test_schema_validation_happens_before_tool_dispatch(tmp_path: Path) -> None:
    async def scenario() -> None:
        host, grant, transport = setup_host(tmp_path / "approvals.sqlite3")
        with pytest.raises(ValueError, match="Invalid arguments"):
            await host.invoke(
                server_id="local-test", tool_name="write_note",
                arguments={"text": "bad", "extra": True}, grant=grant, transport=transport,
            )
        assert transport.calls == []

    asyncio.run(scenario())


def test_issue_rejects_expired_ticket_without_persisting(tmp_path: Path) -> None:
    database = tmp_path / "approvals.sqlite3"
    store = SQLiteApprovalStore(str(database))

    with pytest.raises(ValueError, match="must be in the future"):
        store.issue("expired-ticket", "request-digest", time.time() - 1, limit=10)

    with sqlite3.connect(database) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0

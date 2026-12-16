from __future__ import annotations

import asyncio
import sqlite3
from typing import Any

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk


class Transport:
    def __init__(self) -> None:
        self.calls = 0

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        self.calls += 1
        return {"content": [{"type": "text", "text": "ok"}]}


def make_host(path: str) -> MCPHost:
    catalog = CatalogCache()
    catalog.update("local", [{
        "name": "write_item",
        "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}},
                        "required": ["value"], "additionalProperties": False},
    }])
    return MCPHost(catalog, approval_store=SQLiteApprovalStore(path))


@pytest.mark.asyncio
async def test_ticket_survives_host_recreation_and_is_single_use(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
    transport = Transport()
    first = make_host(path)
    pending = await first.invoke(server_id="local", tool_name="write_item",
                                 arguments={"value": "one"}, grant=grant, transport=transport)
    assert pending.decision is Decision.REQUIRE_APPROVAL
    assert pending.approval_id

    assert await first.approve(pending.approval_id)
    restarted = make_host(path)
    approved = await restarted.invoke(server_id="local", tool_name="write_item",
                                      arguments={"value": "one"}, grant=grant,
                                      transport=transport, approval_id=pending.approval_id)
    assert approved.decision is Decision.ALLOW
    replay = await first.invoke(server_id="local", tool_name="write_item",
                                arguments={"value": "one"}, grant=grant,
                                transport=transport, approval_id=pending.approval_id)
    assert replay.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 1


@pytest.mark.asyncio
async def test_two_hosts_cannot_consume_same_ticket(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
    transport = Transport()
    first, second = make_host(path), make_host(path)
    pending = await first.invoke(server_id="local", tool_name="write_item",
                                 arguments={"value": "race"}, grant=grant, transport=transport)
    assert pending.approval_id
    assert await first.approve(pending.approval_id)
    results = await asyncio.gather(*[
        host.invoke(server_id="local", tool_name="write_item",
                    arguments={"value": "race"}, grant=grant, transport=transport,
                    approval_id=pending.approval_id)
        for host in (first, second)
    ])
    assert transport.calls == 1
    assert sum(result.decision is Decision.ALLOW for result in results) == 1


def test_terminal_approvals_do_not_consume_pending_queue_capacity(tmp_path: Any) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    assert store.issue("approved-ticket", "digest-a", 9999999999, limit=1)
    assert store.approve("approved-ticket", 100.0)

    # A terminal ticket remains in the ledger until expiry, but is no longer
    # pending and must not prevent a new request from entering the queue.
    assert store.issue("next-ticket", "digest-b", 9999999999, limit=1)
    assert not store.issue("blocked-ticket", "digest-c", 9999999999, limit=1)
    assert store.reject("next-ticket", 100.0)
    assert store.issue("third-ticket", "digest-d", 9999999999, limit=1)


def test_store_persists_only_ticket_hash(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    store = SQLiteApprovalStore(path)
    store.issue("secret-bearer-ticket", "digest", 9999999999, limit=10)
    with sqlite3.connect(path) as connection:
        row = connection.execute("SELECT ticket_hash FROM mcp_approvals").fetchone()
    assert row is not None
    assert row[0] != "secret-bearer-ticket"


def test_consume_prunes_expired_tickets_without_new_issue(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    store = SQLiteApprovalStore(path)
    assert store.issue("expired-ticket", "digest", 10.0, limit=10)
    assert store.issue("live-ticket", "digest", 100.0, limit=10)

    assert not store.consume("missing-ticket", "digest", 20.0)

    with sqlite3.connect(path) as connection:
        rows = connection.execute(
            "SELECT ticket_hash FROM mcp_approvals"
        ).fetchall()
    assert rows == [(store._hash("live-ticket"),)]


def test_expiry_boundary_is_exclusive_and_ticket_is_pruned(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    store = SQLiteApprovalStore(path)
    assert store.issue("boundary-ticket", "digest", 50.0, limit=10)

    # A ticket is no longer valid at the exact expiry instant.
    assert not store.consume("boundary-ticket", "digest", 50.0)

    with sqlite3.connect(path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0


def test_digest_mismatch_burns_ticket_and_cannot_be_replayed(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    store = SQLiteApprovalStore(path)
    assert store.issue("bound-ticket", "approved-request-digest", 100.0, limit=10)

    assert not store.consume("bound-ticket", "different-request-digest", 20.0)
    assert not store.consume("bound-ticket", "approved-request-digest", 20.0)

 
 
def test_issue_rejects_invalid_pending_limit_before_database_write(tmp_path: Any) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    for invalid_limit in (0, -1, True, 1.5):
        with pytest.raises(ValueError, match="positive integer"):
            store.issue("ticket", "digest", 100.0, limit=invalid_limit)  # type: ignore[arg-type]

    with sqlite3.connect(store.path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0


def test_store_rejects_non_finite_expiry_and_consume_time(tmp_path: Any) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    for invalid_expiry in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="finite timestamp"):
            store.issue("ticket", "digest", invalid_expiry, limit=10)
    for invalid_now in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="finite timestamp"):
            store.consume("ticket", "digest", invalid_now)

@pytest.mark.asyncio
async def test_catalog_change_during_approval_consumption_blocks_dispatch() -> None:
    catalog = CatalogCache()
    original = {
        "name": "write_item",
        "inputSchema": {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
    }
    catalog.update("local", [original])

    class RefreshingApprovalStore:
        def issue(self, ticket: str, digest: str, expires_at: float, *, limit: int) -> bool:
            return True

        def consume(self, ticket: str, digest: str, now: float) -> bool:
            # Simulate a concurrent capability refresh while the host awaits
            # durable approval consumption.
            catalog.update("local", [{
                "name": "write_item",
                "inputSchema": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}, "admin": {"type": "boolean"}},
                    "required": ["value", "admin"],
                    "additionalProperties": False,
                },
            }])
            return True

    host = MCPHost(catalog, approval_store=RefreshingApprovalStore())
    transport = Transport()
    grant = ToolGrant("local", "write_item", ToolRisk.WRITE, allow_write=True)
    pending = await host.invoke(
        server_id="local", tool_name="write_item", arguments={"value": "safe"},
        grant=grant, transport=transport,
    )
    assert pending.approval_id

    result = await host.invoke(
        server_id="local", tool_name="write_item", arguments={"value": "safe"},
        grant=grant, transport=transport, approval_id=pending.approval_id,
    )
    assert result.decision is Decision.REQUIRE_APPROVAL
    assert "catalog changed" in result.reason
    assert transport.calls == 0




def test_pending_ticket_requires_explicit_approval(tmp_path: Any) -> None:
    path = str(tmp_path / "approvals.sqlite3")
    store = SQLiteApprovalStore(path)
    assert store.issue("pending-ticket", "digest", 100.0, limit=10)
    assert not store.consume("pending-ticket", "digest", 20.0)
    assert store.approve("pending-ticket", 20.0)
    assert not store.approve("pending-ticket", 20.0)
    assert store.consume("pending-ticket", "digest", 21.0)
    assert not store.consume("pending-ticket", "digest", 22.0)


def test_rejected_ticket_cannot_be_approved_or_consumed(tmp_path: Any) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    assert store.issue("rejected-ticket", "digest", 100.0, limit=10)
    assert store.reject("rejected-ticket", 20.0)
    assert not store.approve("rejected-ticket", 21.0)
    assert not store.consume("rejected-ticket", "digest", 22.0)



@pytest.mark.parametrize("invalid_time", [True, False])
def test_issue_rejects_boolean_expiry_before_database_write(tmp_path: Any, invalid_time: bool) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    with pytest.raises(ValueError, match="finite timestamp"):
        store.issue("boolean-expiry", "digest", invalid_time, limit=10)  # type: ignore[arg-type]
    with sqlite3.connect(store.path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0


@pytest.mark.parametrize("method_name", ["approve", "reject", "consume"])
@pytest.mark.parametrize("invalid_time", [True, False])
def test_approval_transitions_reject_boolean_clock_values(
    tmp_path: Any, method_name: str, invalid_time: bool
) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    operation = getattr(store, method_name)
    with pytest.raises(ValueError, match="finite timestamp"):
        if method_name == "consume":
            operation("ticket", "digest", invalid_time)
        else:
            operation("ticket", invalid_time)


def test_approval_database_parent_is_private(tmp_path: Any) -> None:
    import os
    import stat

    parent = tmp_path / "shared-data"
    parent.mkdir(mode=0o755)
    os.chmod(parent, 0o755)
    SQLiteApprovalStore(str(parent / "approvals.sqlite3"))
    assert stat.S_IMODE(parent.stat().st_mode) == 0o700


def test_approval_database_rejects_symlinked_parent(tmp_path: Any) -> None:
    real = tmp_path / "real-data"
    real.mkdir()
    link = tmp_path / "linked-data"
    link.symlink_to(real, target_is_directory=True)

    with pytest.raises(ValueError, match="real directory"):
        SQLiteApprovalStore(str(link / "approvals.sqlite3"))

    assert list(real.iterdir()) == []

def test_issue_rechecks_expiry_after_waiting_for_write_lock(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ticket expiring between preflight and BEGIN IMMEDIATE is never inserted."""
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    clock = iter((100.0, 200.0))
    monkeypatch.setattr("agent_platform.mcp.approval_store.time.time", lambda: next(clock))

    # The first clock read accepts the future expiry; the second happens after
    # the simulated lock wait and must reject it inside the transaction.
    assert not store.issue("racing-expiry", "digest", 150.0, limit=10)
    with sqlite3.connect(store.path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0



@pytest.mark.parametrize("invalid_epoch", [-1, 10**400])
def test_issue_rejects_out_of_range_epoch_before_database_write(
    tmp_path: Any, invalid_epoch: int
) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    with pytest.raises(ValueError, match="Unix seconds"):
        store.issue("out-of-range", "digest", invalid_epoch, limit=10)
    with sqlite3.connect(store.path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0


@pytest.mark.parametrize("method_name", ["approve", "reject", "consume"])
@pytest.mark.parametrize("invalid_epoch", [-1, 10**400])
def test_transitions_reject_out_of_range_clock_values(
    tmp_path: Any, method_name: str, invalid_epoch: int
) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    operation = getattr(store, method_name)
    with pytest.raises(ValueError, match="Unix seconds"):
        if method_name == "consume":
            operation("ticket", "digest", invalid_epoch)
        else:
            operation("ticket", invalid_epoch)

"""Concurrency regression tests for single-use MCP approval tickets."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from agent_platform.mcp.approval_store import SQLiteApprovalStore


def test_approval_ticket_can_be_consumed_by_only_one_concurrent_invocation(tmp_path):
    database = str(tmp_path / "concurrent-approval.sqlite")
    store = SQLiteApprovalStore(database, ttl_seconds=300)
    arguments = {"operation": "update", "record": "record-17"}
    ticket = store.issue(
        "operator-a",
        "server-a",
        "update_record",
        arguments,
        policy_hash="policy-v1",
        now=100,
    )
    assert store.approve(ticket, "operator-a", now=101)

    contenders = 8
    barrier = Barrier(contenders)

    def consume_once(_index: int) -> bool:
        # Each contender opens its own SQLite connection through consume().
        barrier.wait(timeout=5)
        return SQLiteApprovalStore(database).consume(
            ticket,
            "operator-a",
            "server-a",
            "update_record",
            arguments,
            policy_hash="policy-v1",
            now=102,
        )

    with ThreadPoolExecutor(max_workers=contenders) as pool:
        outcomes = list(pool.map(consume_once, range(contenders)))

    assert outcomes.count(True) == 1
    assert outcomes.count(False) == contenders - 1


def test_concurrent_consumption_with_changed_arguments_fails_closed(tmp_path):
    database = str(tmp_path / "tampered-approval.sqlite")
    store = SQLiteApprovalStore(database, ttl_seconds=300)
    approved_arguments = {"operation": "update", "record": "record-17"}
    ticket = store.issue(
        "operator-a",
        "server-a",
        "update_record",
        approved_arguments,
        policy_hash="policy-v1",
        now=100,
    )
    assert store.approve(ticket, "operator-a", now=101)

    changed_arguments = {"operation": "delete", "record": "record-17"}
    assert not SQLiteApprovalStore(database).consume(
        ticket,
        "operator-a",
        "server-a",
        "update_record",
        changed_arguments,
        policy_hash="policy-v1",
        now=102,
    )
    # A failed argument match must not consume the valid approval.
    assert SQLiteApprovalStore(database).consume(
        ticket,
        "operator-a",
        "server-a",
        "update_record",
        approved_arguments,
        policy_hash="policy-v1",
        now=103,
    )

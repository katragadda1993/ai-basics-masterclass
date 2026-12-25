import sqlite3

import pytest

from agent_platform.mcp.authenticated_approval import (
    ApprovalDenied, AuthenticatedApprovalStore,
)


def issue(store, **overrides):
    values = dict(operator_id="alice", server_id="github",
                  tool_name="create_pull_request",
                  arguments={"repo": "org/project", "title": "review"},
                  policy_hash="policy-v1")
    values.update(overrides)
    return store.issue(**values)


def consume(store, ticket, **overrides):
    values = dict(operator_id="alice", server_id="github",
                  tool_name="create_pull_request",
                  arguments={"repo": "org/project", "title": "review"},
                  policy_hash="policy-v1")
    values.update(overrides)
    store.consume(ticket, **values)


def test_approval_is_bound_to_authenticated_operator_and_action(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    ticket = issue(store)
    for change in (
        {"operator_id": "bob"}, {"tool_name": "merge_pull_request"},
        {"arguments": {"repo": "org/project", "title": "changed"}},
        {"server_id": "other-server"},
        {"policy_hash": "changed-policy"},
    ):
        with pytest.raises(ApprovalDenied):
            consume(store, ticket, **change)
    consume(store, ticket)


def test_ticket_is_single_use_and_survives_restart(tmp_path):
    path = tmp_path / "approvals.sqlite"
    ticket = issue(AuthenticatedApprovalStore(path))
    restarted = AuthenticatedApprovalStore(path)
    consume(restarted, ticket)
    with pytest.raises(ApprovalDenied):
        consume(restarted, ticket)


def test_expired_ticket_fails_closed(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    ticket = issue(store, ttl_seconds=5, now=100)
    with pytest.raises(ApprovalDenied):
        consume(store, ticket, now=105)


def test_only_token_hash_is_persisted(tmp_path):
    path = tmp_path / "approvals.sqlite"
    ticket = issue(AuthenticatedApprovalStore(path))
    with sqlite3.connect(path) as db:
        stored = db.execute("SELECT token_hash FROM authenticated_approvals").fetchone()[0]
    assert stored != ticket
    assert len(stored) == 64


@pytest.mark.parametrize("ttl", [0, -1, 3601])
def test_ttl_is_bounded(tmp_path, ttl):
    with pytest.raises(ValueError):
        issue(AuthenticatedApprovalStore(tmp_path / "approvals.sqlite"), ttl_seconds=ttl)


def test_non_json_arguments_are_rejected(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    with pytest.raises(ValueError):
        issue(store, arguments={"invalid": float("nan")})


def test_policy_fingerprint_is_required(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    with pytest.raises(ValueError, match="policy_hash"):
        store.issue(operator_id="alice", server_id="github",
                    tool_name="write", arguments={}, policy_hash="")


def test_concurrent_consumers_cannot_both_use_one_ticket(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    ticket = issue(store)

    def attempt():
        try:
            consume(store, ticket)
            return True
        except ApprovalDenied:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert sorted(results) == [False, True]


@pytest.mark.parametrize("ttl", [True, False, 1.5, "300", 0, -1, 3601])
def test_ttl_requires_bounded_integer(tmp_path, ttl):
    store = AuthenticatedApprovalStore(tmp_path / "strict-ttl.sqlite")
    with pytest.raises(ValueError, match="ttl_seconds"):
        issue(store, ttl_seconds=ttl)


@pytest.mark.parametrize("now", [True, "100", float("nan"), float("inf"), float("-inf")])
def test_issue_rejects_invalid_clock(tmp_path, now):
    store = AuthenticatedApprovalStore(tmp_path / "strict-clock.sqlite")
    with pytest.raises(ValueError, match="finite timestamp"):
        issue(store, now=now)


@pytest.mark.parametrize("arguments", [
    [], "not-an-object", {1: "integer key"}, {"nested": {False: "boolean key"}},
    {"bad": float("nan")}, {"bad": float("inf")},
])
def test_issue_rejects_non_json_or_ambiguous_arguments(tmp_path, arguments):
    store = AuthenticatedApprovalStore(tmp_path / "strict-json.sqlite")
    with pytest.raises(ValueError, match="approval"):
        issue(store, arguments=arguments)


def test_issue_rejects_deep_and_oversized_arguments(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "bounded.sqlite")
    deep = {}
    cursor = deep
    for _ in range(66):
        cursor["nested"] = {}
        cursor = cursor["nested"]
    with pytest.raises(ValueError, match="nesting depth"):
        issue(store, arguments=deep)
    with pytest.raises(ValueError, match="256 KiB"):
        issue(store, arguments={"payload": "x" * 262_145})


def test_consume_rejects_invalid_clock_and_arguments_without_consuming_ticket(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "consume-boundary.sqlite")
    ticket = issue(store)
    with pytest.raises(ValueError, match="finite timestamp"):
        consume(store, ticket, now=float("nan"))
    with pytest.raises(ValueError, match="JSON object"):
        consume(store, ticket, arguments=[])
    # Invalid attempts must not mutate the durable ticket.
    consume(store, ticket)



def test_many_independent_store_instances_race_for_one_ticket(tmp_path):
    """Exercise SQLite's cross-connection transaction, not just async scheduling."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = tmp_path / "cross-connection-race.sqlite"
    issuer = AuthenticatedApprovalStore(path)
    ticket = issue(issuer)
    workers = 16
    stores = [AuthenticatedApprovalStore(path) for _ in range(workers)]
    barrier = Barrier(workers)

    def attempt(store):
        barrier.wait(timeout=5)
        try:
            consume(store, ticket)
            return "consumed"
        except ApprovalDenied:
            return "denied"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(attempt, stores))

    assert results.count("consumed") == 1
    assert results.count("denied") == workers - 1

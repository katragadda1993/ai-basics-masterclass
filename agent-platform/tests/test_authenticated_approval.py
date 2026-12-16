import sqlite3

import pytest

from agent_platform.mcp.authenticated_approval import (
    ApprovalDenied, AuthenticatedApprovalStore,
)


def issue(store, **overrides):
    values = dict(operator_id="alice", server_id="github",
                  tool_name="create_pull_request",
                  arguments={"repo": "org/project", "title": "review"})
    values.update(overrides)
    return store.issue(**values)


def consume(store, ticket, **overrides):
    values = dict(operator_id="alice", server_id="github",
                  tool_name="create_pull_request",
                  arguments={"repo": "org/project", "title": "review"})
    values.update(overrides)
    store.consume(ticket, **values)


def test_approval_is_bound_to_authenticated_operator_and_action(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    ticket = issue(store)
    with pytest.raises(ApprovalDenied):
        consume(store, ticket, operator_id="bob")
    with pytest.raises(ApprovalDenied):
        consume(store, ticket, tool_name="merge_pull_request")
    with pytest.raises(ApprovalDenied):
        consume(store, ticket, arguments={"repo": "org/project", "title": "changed"})
    with pytest.raises(ApprovalDenied):
        consume(store, ticket, server_id="other-server")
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
        stored = db.execute(
            "SELECT token_hash FROM authenticated_approvals"
        ).fetchone()[0]
    assert stored != ticket
    assert len(stored) == 64


@pytest.mark.parametrize("ttl", [0, -1, 3601])
def test_ttl_is_bounded(tmp_path, ttl):
    with pytest.raises(ValueError):
        issue(AuthenticatedApprovalStore(tmp_path / "approvals.sqlite"),
              ttl_seconds=ttl)


def test_non_json_arguments_are_rejected(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    with pytest.raises(ValueError):
        issue(store, arguments={"invalid": float("nan")})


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

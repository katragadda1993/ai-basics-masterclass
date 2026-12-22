"""Regression tests for MCP approval identity and policy binding.

These tests exercise the durable ticket store directly; they do not contact
remote MCP servers or execute tools.
"""
from agent_platform.mcp.approval_store import SQLiteApprovalStore


def _approved_ticket(tmp_path, *, now=1_000.0):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=60)
    ticket = store.issue(
        "operator-a", "server-a", "publish_report",
        {"destination": "workspace-a", "title": "Quarterly report"},
        policy_hash="write-policy-v1", now=now,
    )
    assert store.approve(ticket, "operator-a", now=now + 1)
    return store, ticket


def test_approval_is_bound_to_operator_server_tool_arguments_and_policy(tmp_path):
    store, ticket = _approved_ticket(tmp_path)
    args = {"destination": "workspace-a", "title": "Quarterly report"}

    # A ticket must not become a capability token for a different operation.
    assert not store.consume(
        ticket, "operator-b", "server-a", "publish_report", args,
        policy_hash="write-policy-v1", now=1_002,
    )
    assert not store.consume(
        ticket, "operator-a", "server-b", "publish_report", args,
        policy_hash="write-policy-v1", now=1_002,
    )
    assert not store.consume(
        ticket, "operator-a", "server-a", "delete_report", args,
        policy_hash="write-policy-v1", now=1_002,
    )
    assert not store.consume(
        ticket, "operator-a", "server-a", "publish_report",
        {"destination": "workspace-b", "title": "Quarterly report"},
        policy_hash="write-policy-v1", now=1_002,
    )
    # A changed policy fingerprint (including a changed risk classification)
    # invalidates the old approval even if the operation payload is unchanged.
    assert not store.consume(
        ticket, "operator-a", "server-a", "publish_report", args,
        policy_hash="consequential-policy-v2", now=1_002,
    )

    assert store.consume(
        ticket, "operator-a", "server-a", "publish_report", args,
        policy_hash="write-policy-v1", now=1_002,
    )


def test_approval_is_single_use_and_expiring(tmp_path):
    store, ticket = _approved_ticket(tmp_path)
    args = {"destination": "workspace-a", "title": "Quarterly report"}
    assert store.consume(
        ticket, "operator-a", "server-a", "publish_report", args,
        policy_hash="write-policy-v1", now=1_002,
    )
    assert not store.consume(
        ticket, "operator-a", "server-a", "publish_report", args,
        policy_hash="write-policy-v1", now=1_003,
    )

    expired = store.issue(
        "operator-a", "server-a", "publish_report", args,
        policy_hash="write-policy-v1", now=2_000,
    )
    assert store.approve(expired, "operator-a", now=2_001)
    assert not store.consume(
        expired, "operator-a", "server-a", "publish_report", args,
        policy_hash="write-policy-v1", now=2_061,
    )


def test_approval_cannot_be_approved_by_another_operator(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=60)
    ticket = store.issue(
        "operator-a", "server-a", "write_tool", {"value": 1},
        policy_hash="policy-v1", now=10,
    )
    assert not store.approve(ticket, "operator-b", now=11)
    assert store.approve(ticket, "operator-a", now=11)


def test_policy_fingerprint_is_mandatory_and_missing_fingerprint_fails_closed(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=60)
    args = {"operation": "publish"}

    # A caller cannot mint a ticket that is detached from the current policy.
    import pytest

    with pytest.raises(ValueError, match="policy_hash is required"):
        store.issue("operator-a", "server-a", "publish", args, now=10)

    ticket = store.issue(
        "operator-a", "server-a", "publish", args,
        policy_hash="policy-v1", now=10,
    )
    assert store.approve(ticket, "operator-a", now=11)
    # A dispatcher that accidentally omits the policy fingerprint cannot
    # consume an otherwise valid approval.
    assert not store.consume(
        ticket, "operator-a", "server-a", "publish", args,
        policy_hash=None, now=12,
    )
    assert store.consume(
        ticket, "operator-a", "server-a", "publish", args,
        policy_hash="policy-v1", now=12,
    )


def test_empty_identity_fields_cannot_mint_approval(tmp_path):
    import pytest

    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=60)
    with pytest.raises(ValueError, match="operator_id"):
        store.issue("", "server-a", "publish", {}, policy_hash="policy-v1")
    with pytest.raises(ValueError, match="server_id"):
        store.issue("operator-a", " ", "publish", {}, policy_hash="policy-v1")
    with pytest.raises(ValueError, match="tool_name"):
        store.issue("operator-a", "server-a", "", {}, policy_hash="policy-v1")



def test_approval_store_rejects_unbounded_or_ambiguous_ttl(tmp_path):
    import pytest

    db = str(tmp_path / "ttl.sqlite")
    for ttl in (True, False, 0, -1, 1.5, "60", 86_401):
        with pytest.raises(ValueError, match="ttl_seconds"):
            SQLiteApprovalStore(db, ttl_seconds=ttl)


def test_approval_store_rejects_non_finite_or_boolean_timestamps(tmp_path):
    import math
    import pytest

    store = SQLiteApprovalStore(str(tmp_path / "time.sqlite"), ttl_seconds=60)
    for stamp in (True, False, float("nan"), float("inf"), float("-inf"), "100"):
        with pytest.raises(ValueError, match="finite timestamp"):
            store.issue(
                "operator-a", "server-a", "write_tool", {},
                policy_hash="policy-v1", now=stamp,
            )


def test_timestamp_defaults_to_wall_clock_and_accepts_finite_values(tmp_path, monkeypatch):
    import time

    store = SQLiteApprovalStore(str(tmp_path / "clock.sqlite"), ttl_seconds=60)
    monkeypatch.setattr(time, "time", lambda: 1234.5)
    assert store._timestamp(None) == 1234.5
    assert store._timestamp(10) == 10.0
    assert store._timestamp(10.25) == 10.25
    ticket = store.issue(
        "operator-a", "server-a", "write_tool", {},
        policy_hash="policy-v1", now=None,
    )
    assert store.approve(ticket, "operator-a", now=1235.0)

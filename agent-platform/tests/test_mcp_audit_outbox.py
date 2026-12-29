from __future__ import annotations

import pytest

from agent_platform.mcp.audit_outbox import SQLiteAuditOutbox


def test_enqueue_is_idempotent_and_rejects_key_reuse(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    payload = {"outcome": "write_authorized", "server_id": "local"}
    assert store.enqueue("evt-1", "op-1", payload, now=10)
    assert not store.enqueue("evt-1", "op-1", payload, now=11)
    with pytest.raises(ValueError, match="different content"):
        store.enqueue("evt-1", "op-2", payload, now=12)


def test_claim_and_terminal_state_survive_reopen(tmp_path):
    path = str(tmp_path / "audit.sqlite")
    store = SQLiteAuditOutbox(path)
    store.enqueue("evt-1", "op-1", {"status": "unknown"}, now=10)
    claimed = store.claim(now=11, lease_seconds=5)
    assert claimed == [{
        "event_id": "evt-1", "operation_id": "op-1",
        "payload": {"status": "unknown"}, "attempt": 1,
    }]
    assert store.finish("evt-1", "outcome_unknown", now=12)
    reopened = SQLiteAuditOutbox(path)
    row = reopened.get("evt-1")
    assert row is not None
    assert row["state"] == "outcome_unknown"
    assert row["attempts"] == 1
    assert reopened.claim(now=100) == []


def test_expired_audit_relay_lease_requeues_same_event_id(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    store.enqueue("evt-1", "op-1", {"status": "dispatched"}, now=10)
    assert store.claim(now=11, lease_seconds=2)[0]["event_id"] == "evt-1"
    replay = store.claim(now=14, lease_seconds=2)
    assert replay[0]["event_id"] == "evt-1"
    assert replay[0]["attempt"] == 2


def test_only_dispatched_events_can_finish_and_inputs_are_bounded(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    store.enqueue("evt-1", "op-1", {}, now=10)
    assert not store.finish("evt-1", "completed", now=11)
    with pytest.raises(ValueError):
        store.claim(limit=True)
    with pytest.raises(ValueError):
        store.enqueue("evt-2", "op-2", {"bad": object()})
    with pytest.raises(ValueError):
        SQLiteAuditOutbox(":memory:")


def test_audit_delivery_retries_are_bounded_and_do_not_repeat_action(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    store.enqueue("evt-poison", "op-original", {"outcome": "succeeded"}, now=10)

    first = store.claim(now=11, lease_seconds=1, max_attempts=2)
    assert [event["event_id"] for event in first] == ["evt-poison"]
    assert first[0]["attempt"] == 1

    second = store.claim(now=13, lease_seconds=1, max_attempts=2)
    assert [event["event_id"] for event in second] == ["evt-poison"]
    assert second[0]["attempt"] == 2

    # The second lease expires. The event is terminally failed instead of
    # being delivered forever; this only affects audit delivery, not op-original.
    assert store.claim(now=15, lease_seconds=1, max_attempts=2) == []
    row = store.get("evt-poison")
    assert row is not None
    assert row["state"] == "failed"
    assert row["attempts"] == 2
    assert row["operation_id"] == "op-original"


def test_audit_delivery_retry_limit_is_validated(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    with pytest.raises(ValueError, match="max_attempts"):
        store.claim(max_attempts=True)
    with pytest.raises(ValueError, match="max_attempts"):
        store.claim(max_attempts=0)

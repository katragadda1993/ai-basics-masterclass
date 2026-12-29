from __future__ import annotations

import pytest
import sqlite3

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
    assert len(claimed) == 1
    assert claimed[0]["event_id"] == "evt-1"
    assert claimed[0]["operation_id"] == "op-1"
    assert claimed[0]["payload"] == {"status": "unknown"}
    assert claimed[0]["attempt"] == 1
    assert claimed[0]["lease_token"]
    assert store.finish(
        "evt-1", "outcome_unknown", lease_token=claimed[0]["lease_token"], now=12
    )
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
    assert replay[0]["lease_token"]


def test_only_dispatched_events_can_finish_and_inputs_are_bounded(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    store.enqueue("evt-1", "op-1", {}, now=10)
    assert not store.finish("evt-1", "completed", lease_token="unclaimed", now=11)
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


def test_stale_worker_cannot_finish_reclaimed_lease(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "fenced.sqlite"))
    store.enqueue("evt-1", "op-1", {"status": "pending"}, now=10)

    first = store.claim(now=11, lease_seconds=2)[0]
    second = store.claim(now=14, lease_seconds=2)[0]

    assert first["lease_token"] != second["lease_token"]
    assert not store.finish(
        "evt-1", "completed", lease_token=first["lease_token"], now=15
    )
    row = store.get("evt-1")
    assert row is not None
    assert row["state"] == "dispatched"

    assert store.finish(
        "evt-1", "completed", lease_token=second["lease_token"], now=16
    )
    assert store.get("evt-1")["state"] == "completed"


def test_expired_lease_cannot_finish_before_another_worker_reclaims_it(tmp_path):
    store = SQLiteAuditOutbox(str(tmp_path / "expired.sqlite"))
    store.enqueue("evt-expired", "op-expired", {"status": "pending"}, now=10)
    claim = store.claim(now=11, lease_seconds=2)[0]

    # The token is still the stored token, but the lease expired at t=13.
    # A delayed worker must not acknowledge after expiry even before reclaim.
    assert not store.finish(
        "evt-expired", "completed", lease_token=claim["lease_token"], now=13
    )
    row = store.get("evt-expired")
    assert row is not None
    assert row["state"] == "dispatched"

    reclaimed = store.claim(now=14, lease_seconds=2)[0]
    assert reclaimed["event_id"] == "evt-expired"
    assert reclaimed["lease_token"] != claim["lease_token"]
    assert store.finish(
        "evt-expired", "completed", lease_token=reclaimed["lease_token"], now=15
    )


def test_existing_outbox_schema_migrates_lease_token_additively(tmp_path):
    path = str(tmp_path / "legacy.sqlite")
    db = sqlite3.connect(path)
    db.execute(
        """CREATE TABLE audit_outbox (
            event_id TEXT PRIMARY KEY,
            operation_id TEXT NOT NULL,
            payload TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN
                ('pending','dispatched','completed','failed','outcome_unknown')),
            attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
            lease_until REAL,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )"""
    )
    db.execute(
        "INSERT INTO audit_outbox(event_id,operation_id,payload,state,created_at,updated_at) "
        "VALUES('legacy','op-legacy','{}','pending',1,1)"
    )
    db.commit()
    db.close()

    store = SQLiteAuditOutbox(path)
    db = sqlite3.connect(path)
    columns = {row[1] for row in db.execute("PRAGMA table_info(audit_outbox)")}
    db.close()
    assert "lease_token" in columns
    claimed = store.claim(now=2)[0]
    assert claimed["event_id"] == "legacy"
    assert claimed["lease_token"]

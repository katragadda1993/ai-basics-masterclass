from __future__ import annotations

import asyncio

import pytest

from agent_platform.mcp.audit_outbox import SQLiteAuditOutbox
from agent_platform.mcp.audit_relay import AuditOutboxRelay


@pytest.mark.asyncio
async def test_relay_delivers_and_completes_audit_event(tmp_path):
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    outbox.enqueue("event-1", "operation-1", {"kind": "tool_completed"})
    received = []

    async def consume(event_id, operation_id, payload):
        received.append((event_id, operation_id, payload))

    report = await AuditOutboxRelay(outbox, consume).run_once()

    assert (report.claimed, report.completed, report.delivery_errors) == (1, 1, 0)
    assert received == [("event-1", "operation-1", {"kind": "tool_completed"})]
    assert outbox.get("event-1")["state"] == "completed"


@pytest.mark.asyncio
async def test_failed_delivery_is_retried_with_same_event_id_after_lease_expiry(tmp_path, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("agent_platform.mcp.audit_outbox.time.time", lambda: clock[0])
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    outbox.enqueue("event-stable", "operation-stable", {"kind": "tool_completed"})
    calls = []

    async def flaky_consumer(event_id, operation_id, payload):
        calls.append(event_id)
        if len(calls) == 1:
            raise RuntimeError("temporary downstream failure")

    relay = AuditOutboxRelay(outbox, flaky_consumer, lease_seconds=10, delivery_timeout_seconds=2)
    first = await relay.run_once()
    assert first.delivery_errors == 1
    assert outbox.get("event-stable")["state"] == "dispatched"

    clock[0] = 111.0
    second = await relay.run_once()
    assert second.completed == 1
    assert calls == ["event-stable", "event-stable"]
    assert outbox.get("event-stable")["state"] == "completed"


@pytest.mark.asyncio
async def test_cancelled_delivery_keeps_event_recoverable(tmp_path, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("agent_platform.mcp.audit_outbox.time.time", lambda: clock[0])
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    outbox.enqueue("event-cancel", "operation-cancel", {"kind": "tool_completed"})
    started = asyncio.Event()

    async def blocked_consumer(event_id, operation_id, payload):
        started.set()
        await asyncio.Event().wait()

    relay = AuditOutboxRelay(outbox, blocked_consumer, lease_seconds=10, delivery_timeout_seconds=5)
    task = asyncio.create_task(relay.run_once())
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert outbox.get("event-cancel")["state"] == "dispatched"

    clock[0] = 111.0
    recovered = outbox.claim(lease_seconds=10)
    assert len(recovered) == 1
    assert recovered[0]["event_id"] == "event-cancel"


def test_relay_rejects_timeout_not_shorter_than_lease(tmp_path):
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))

    async def consume(event_id, operation_id, payload):
        return None

    with pytest.raises(ValueError):
        AuditOutboxRelay(outbox, consume, lease_seconds=10, delivery_timeout_seconds=10)

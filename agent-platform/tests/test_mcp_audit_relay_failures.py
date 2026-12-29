from __future__ import annotations

import asyncio

import pytest

from agent_platform.mcp.audit_outbox import SQLiteAuditOutbox
from agent_platform.mcp.audit_relay import AuditOutboxRelay


@pytest.mark.asyncio
async def test_delivery_timeout_leaves_only_audit_event_for_retry(tmp_path, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("agent_platform.mcp.audit_outbox.time.time", lambda: clock[0])
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    outbox.enqueue("event-timeout", "operation-already-finished", {"status": "succeeded"})
    deliveries: list[str] = []
    cancelled = asyncio.Event()

    async def slow_consumer(event_id, operation_id, payload):
        deliveries.append(event_id)
        try:
            await asyncio.sleep(1)
        finally:
            cancelled.set()

    relay = AuditOutboxRelay(
        outbox,
        slow_consumer,
        lease_seconds=10,
        delivery_timeout_seconds=0.01,
    )
    report = await relay.run_once()

    assert report.claimed == 1
    assert report.completed == 0
    assert report.delivery_errors == 1
    assert await asyncio.wait_for(cancelled.wait(), timeout=0.2)
    assert outbox.get("event-timeout")["state"] == "dispatched"

    # Expiry replays the audit envelope with its stable ID. It must not replay
    # operation-already-finished; the relay has no executor/action callback.
    clock[0] = 111.0
    async def recover_consumer(event_id, operation_id, payload):
        deliveries.append(event_id)
        assert operation_id == "operation-already-finished"
        assert payload == {"status": "succeeded"}

    recovered = await AuditOutboxRelay(
        outbox,
        recover_consumer,
        lease_seconds=10,
        delivery_timeout_seconds=1,
    ).run_once()

    assert recovered.completed == 1
    assert deliveries == ["event-timeout", "event-timeout"]
    assert outbox.get("event-timeout")["state"] == "completed"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"lease_seconds": float("nan")},
        {"lease_seconds": float("inf")},
        {"idle_sleep_seconds": float("nan")},
        {"idle_sleep_seconds": float("inf")},
        {"delivery_timeout_seconds": float("nan")},
    ],
)
def test_relay_rejects_non_finite_timing_configuration(tmp_path, kwargs):
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))

    async def consume(event_id, operation_id, payload):
        return None

    with pytest.raises(ValueError):
        AuditOutboxRelay(outbox, consume, **kwargs)

from __future__ import annotations

import pytest

from agent_platform.mcp.audit_outbox import SQLiteAuditOutbox
from agent_platform.mcp.audit_relay import AuditOutboxRelay
from agent_platform.mcp.audit_sink import SQLiteAuditSink


@pytest.mark.asyncio
async def test_sink_persists_relayable_audit_envelope(tmp_path):
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    sink = SQLiteAuditSink(outbox)

    await sink({
        "outcome": "write_authorized",
        "server_id": "server-a",
        "tool_name": "publish",
        "risk": "consequential",
    })

    claimed = outbox.claim()
    assert len(claimed) == 1
    event = claimed[0]
    assert event["payload"] == {
        "schema_version": 1,
        "outcome": "write_authorized",
        "server_id": "server-a",
        "tool_name": "publish",
        "risk": "consequential",
    }


@pytest.mark.asyncio
async def test_sink_rejects_untrusted_or_secret_bearing_fields(tmp_path):
    sink = SQLiteAuditSink(SQLiteAuditOutbox(str(tmp_path / "audit.sqlite")))

    with pytest.raises(ValueError, match="unsupported audit event fields"):
        await sink({"outcome": "succeeded", "api_key": "never-store-this"})

    with pytest.raises(ValueError, match="invalid audit field"):
        await sink({"outcome": 42})


@pytest.mark.asyncio
async def test_sink_event_is_delivered_by_relay_without_operation_replay(tmp_path):
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    sink = SQLiteAuditSink(outbox)
    await sink({
        "outcome": "succeeded",
        "server_id": "server-a",
        "tool_name": "read_status",
        "risk": "read",
    })
    received = []

    async def consume(event_id, operation_id, payload):
        received.append((event_id, operation_id, payload))

    report = await AuditOutboxRelay(outbox, consume).run_once()

    assert report.completed == 1
    assert len(received) == 1
    assert received[0][2]["outcome"] == "succeeded"
    assert outbox.get(received[0][0])["state"] == "completed"


@pytest.mark.asyncio
async def test_sink_stable_ids_make_audit_write_retry_idempotent(tmp_path):
    outbox = SQLiteAuditOutbox(str(tmp_path / "audit.sqlite"))
    sink = SQLiteAuditSink(outbox)
    event = {
        "event_id": "audit-event-42",
        "operation_id": "mcp-operation-7",
        "outcome": "succeeded",
        "server_id": "server-a",
        "tool_name": "read_status",
        "risk": "read",
    }

    await sink(event)
    await sink(event)

    claimed = outbox.claim()
    assert len(claimed) == 1
    assert claimed[0]["event_id"] == "audit-event-42"
    assert claimed[0]["operation_id"] == "mcp-operation-7"
    assert "event_id" not in claimed[0]["payload"]
    assert "operation_id" not in claimed[0]["payload"]


@pytest.mark.asyncio
async def test_sink_rejects_stable_id_reuse_with_changed_payload(tmp_path):
    sink = SQLiteAuditSink(SQLiteAuditOutbox(str(tmp_path / "audit.sqlite")))
    base = {
        "event_id": "audit-event-42",
        "operation_id": "mcp-operation-7",
        "outcome": "succeeded",
        "server_id": "server-a",
        "tool_name": "read_status",
        "risk": "read",
    }
    await sink(base)
    changed = {**base, "outcome": "failed"}

    with pytest.raises(ValueError, match="event_id already exists with different content"):
        await sink(changed)


@pytest.mark.asyncio
async def test_sink_rejects_invalid_or_colliding_stable_ids(tmp_path):
    sink = SQLiteAuditSink(SQLiteAuditOutbox(str(tmp_path / "audit.sqlite")))
    base = {
        "outcome": "succeeded",
        "server_id": "server-a",
        "tool_name": "read_status",
        "risk": "read",
    }

    with pytest.raises(ValueError, match="invalid audit field"):
        await sink({**base, "event_id": ""})
    with pytest.raises(ValueError, match="must be distinct"):
        await sink({**base, "event_id": "same", "operation_id": "same"})

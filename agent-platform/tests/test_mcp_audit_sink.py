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

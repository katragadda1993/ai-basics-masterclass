from __future__ import annotations

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate


class Connection:
    def __init__(self):
        self.calls = []

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return {"content": [{"type": "text", "text": "ok"}], "structuredContent": {"ok": True}}


async def _noop_audit(_event):
    return None


def setup(tmp_path, *, grant=True, audit=None):
    if audit is None:
        audit = _noop_audit
    catalog = CatalogCache()
    catalog.update("local", [
        {"name": "read_item", "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"], "additionalProperties": False}},
        {"name": "write_item", "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}},
    ], risk_overrides={"read_item": "read", "write_item": "write"})
    conn = Connection()
    subjects = {"alice-session": "alice", "mallory-session": "mallory"}
    gate = MCPInvocationGate(
        catalog, SQLiteApprovalStore(str(tmp_path / "approvals.db")),
        lambda _: conn, lambda operator, server, tool, risk: grant,
        lambda credential: subjects.get(credential), audit,
    )
    return gate, conn, catalog


@pytest.mark.asyncio
async def test_read_call_requires_exact_grant_and_valid_schema(tmp_path):
    gate, conn, _ = setup(tmp_path)
    assert await gate.invoke("alice-session", "local", "read_item", {"id": 1}) == {"content": [{"type": "text", "text": "ok"}], "structuredContent": {"ok": True}}
    assert len(conn.calls) == 1
    with pytest.raises(ValueError, match="invalid arguments"):
        await gate.invoke("alice-session", "local", "read_item", {"id": "1"})
    denied, denied_conn, _ = setup(tmp_path / "denied", grant=False)
    with pytest.raises(PermissionError, match="no grant"):
        await denied.invoke("alice-session", "local", "read_item", {"id": 1})
    assert denied_conn.calls == []


@pytest.mark.asyncio
async def test_write_requires_argument_bound_single_use_approval(tmp_path):
    gate, conn, _ = setup(tmp_path)
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket
    assert gate.approvals.approve(ticket, "alice")
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke("alice-session", "local", "write_item", {"value": "changed"}, approval_ticket=ticket)
    assert conn.calls == []
    ticket2 = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket2 and gate.approvals.approve(ticket2, "alice")
    assert await gate.invoke("alice-session", "local", "write_item", {"value": "safe"}, approval_ticket=ticket2) == {"ok": True}
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke("alice-session", "local", "write_item", {"value": "safe"}, approval_ticket=ticket2)
    assert len(conn.calls) == 1


@pytest.mark.asyncio
async def test_no_connection_resolution_before_authorization(tmp_path):
    gate, _, _ = setup(tmp_path, grant=False)
    with pytest.raises(PermissionError):
        await gate.invoke("alice-session", "local", "write_item", {"value": "x"})


def test_catalog_reads_cannot_mutate_cached_schema_or_risk(tmp_path):
    _, _, catalog = setup(tmp_path)
    exposed = catalog.get("local")
    exposed[0]["inputSchema"]["properties"]["id"]["type"] = "string"
    exposed[0]["_risk"] = "consequential"
    found = catalog.find("local", "read_item")
    assert found is not None
    assert found["_risk"] == "read"
    with pytest.raises(ValueError, match="invalid arguments"):
        catalog.validate_arguments("local", "read_item", {"id": "1"})


def test_catalog_normalizes_caller_owned_data_without_aliasing():
    source = [{"name": "nested", "inputSchema": {"type": "object", "properties": {"meta": {"type": "object"}}}}]
    catalog = CatalogCache()
    catalog.update("local", source)
    source[0]["inputSchema"]["properties"]["meta"]["type"] = "string"
    assert catalog.validate_arguments("local", "nested", {"meta": {}}) == {"meta": {}}
    with pytest.raises(ValueError, match="invalid arguments"):
        catalog.validate_arguments("local", "nested", {"meta": "changed"})


def test_approval_ticket_cannot_be_approved_or_consumed_by_another_operator(tmp_path):
    gate, conn, _ = setup(tmp_path)
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket
    assert not gate.approvals.approve(ticket, "mallory")
    assert gate.approvals.approve(ticket, "alice")
    assert not gate.approvals.consume(ticket, "mallory", "local", "write_item", {"value": "safe"})
    assert gate.approvals.consume(ticket, "alice", "local", "write_item", {"value": "safe"})
    assert conn.calls == []


@pytest.mark.asyncio
async def test_untrusted_operator_id_is_not_accepted_as_credential(tmp_path):
    gate, conn, _ = setup(tmp_path)
    with pytest.raises(PermissionError, match="authentication failed"):
        await gate.invoke("alice", "local", "read_item", {"id": 1})
    assert conn.calls == []


@pytest.mark.asyncio
async def test_tool_timeout_cancels_call_and_records_unknown_write_outcome(tmp_path):
    import asyncio

    events = []
    gate, conn, _ = setup(tmp_path, audit=lambda event: _append_event(events, event))
    gate.tool_timeout_seconds = 0.01
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "once"})
    assert ticket and gate.approvals.approve(ticket, "alice")
    cancelled = asyncio.Event()

    async def slow_call(name, arguments):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.set()
            raise

    conn.call_tool = slow_call
    with pytest.raises(TimeoutError):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )
    assert cancelled.is_set()
    assert events[-1] == {
        "outcome": "timed_out",
        "server_id": "local",
        "tool_name": "write_item",
        "risk": "write",
        "side_effect_status": "unknown",
    }
    # The approval was consumed before dispatch. Never auto-replay a write
    # whose remote side effect may have completed before the timeout.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )
    assert conn.calls == []


async def _append_event(events, event):
    events.append(event)


@pytest.mark.asyncio
async def test_authentication_failure_precedes_grant_and_connection(tmp_path):
    catalog = CatalogCache()
    catalog.update("local", [{
        "name": "read_item",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
    }], risk_overrides={"read_item": "read"})
    calls = []
    def reject(_credential):
        calls.append("authenticate")
        return None
    gate = MCPInvocationGate(
        catalog, SQLiteApprovalStore(str(tmp_path / "auth.db")),
        lambda _server: calls.append("connection"),
        lambda *_args: calls.append("grant") or True,
        reject,
    )
    with pytest.raises(PermissionError, match="authentication failed"):
        await gate.invoke("untrusted", "local", "read_item", {"id": 1})
    assert calls == ["authenticate"]


@pytest.mark.asyncio
async def test_grant_uses_canonical_authenticated_subject_not_credential(tmp_path):
    catalog = CatalogCache()
    catalog.update("local", [{
        "name": "read_item",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
    }], risk_overrides={"read_item": "read"})
    conn = Connection()
    grant_subjects = []
    gate = MCPInvocationGate(
        catalog, SQLiteApprovalStore(str(tmp_path / "subject.db")),
        lambda _server: conn,
        lambda subject, *_args: grant_subjects.append(subject) or subject == "canonical-user",
        lambda credential: "canonical-user" if credential == "signed-session" else None,
    )
    await gate.invoke("signed-session", "local", "read_item", {"id": 2})
    assert grant_subjects == ["canonical-user"]
    assert len(conn.calls) == 1


@pytest.mark.asyncio
async def test_catalog_change_invalidates_pending_approval(tmp_path):
    gate, conn, catalog = setup(tmp_path)
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket
    assert gate.approvals.approve(ticket, "alice")

    # A rediscovered schema or changed operator risk policy requires fresh review.
    catalog.update(
        "local",
        [
            {"name": "read_item", "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"], "additionalProperties": False}},
            {"name": "write_item", "description": "Changed behavior", "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}},
        ],
        risk_overrides={"read_item": "read", "write_item": "write"},
    )
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "safe"},
            approval_ticket=ticket,
        )
    assert conn.calls == []


def test_approval_ticket_is_consumed_at_most_once_under_concurrency(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    store = SQLiteApprovalStore(str(tmp_path / "concurrent.db"))
    ticket = store.issue(
        "alice", "local", "write_item", {"value": "once"}, policy_hash="policy-v1"
    )
    assert store.approve(ticket, "alice")
    barrier = Barrier(8)

    def consume():
        barrier.wait(timeout=5)
        return store.consume(
            ticket, "alice", "local", "write_item",
            {"value": "once"}, policy_hash="policy-v1",
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(lambda _index: consume(), range(8)))

    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 7


@pytest.mark.asyncio
async def test_invocation_passes_exact_cached_schema_to_schema_aware_transport(tmp_path):
    class SchemaAwareConnection(Connection):
        def __init__(self):
            super().__init__()
            self.schemas = []

        async def call_tool_with_schema(self, name, arguments, *, input_schema):
            self.schemas.append(input_schema)
            return await self.call_tool(name, arguments)

    catalog = CatalogCache()
    discovered_schema = {
        "type": "object",
        "properties": {"value": {"type": "string", "x-mcp-header": "Tenant"}},
        "required": ["value"],
        "additionalProperties": False,
    }
    catalog.update("stateless", [
        {"name": "write_item", "inputSchema": discovered_schema}
    ], risk_overrides={"write_item": "write"})
    connection = SchemaAwareConnection()
    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "schema-aware.db")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit=_noop_audit,
    )
    ticket = gate.prepare("alice-session", "stateless", "write_item", {"value": "acme"})
    assert ticket and gate.approvals.approve(ticket, "alice")
    await gate.invoke(
        "alice-session", "stateless", "write_item", {"value": "acme"},
        approval_ticket=ticket,
    )
    assert connection.schemas == [discovered_schema]


@pytest.mark.asyncio
async def test_legacy_connection_keeps_two_argument_call_contract(tmp_path):
    gate, connection, _ = setup(tmp_path)
    await gate.invoke("alice-session", "local", "read_item", {"id": 9})
    assert connection.calls == [("read_item", {"id": 9})]


@pytest.mark.asyncio
async def test_write_fails_closed_when_audit_sink_is_missing(tmp_path):
    gate, connection, _ = setup(tmp_path)
    gate.audit = None
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket and gate.approvals.approve(ticket, "alice")
    with pytest.raises(PermissionError, match="durable audit sink required"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "safe"},
            approval_ticket=ticket,
        )
    assert connection.calls == []


@pytest.mark.asyncio
async def test_write_fails_closed_when_audit_sink_errors(tmp_path):
    async def broken_audit(_event):
        raise OSError("audit database unavailable")

    gate, connection, _ = setup(tmp_path, audit=broken_audit)
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket and gate.approvals.approve(ticket, "alice")
    with pytest.raises(PermissionError, match="audit sink unavailable"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "safe"},
            approval_ticket=ticket,
        )
    assert connection.calls == []


@pytest.mark.asyncio
async def test_prepare_binds_approval_to_snapshot_before_store_callback(tmp_path):
    gate, conn, catalog = setup(tmp_path)
    original_issue = gate.approvals.issue

    def mutate_then_issue(*args, **kwargs):
        # Simulate another thread refreshing the catalog between the policy
        # snapshot and approval persistence. The ticket must retain the
        # original snapshot fingerprint, not silently adopt the new one.
        catalog.update(
            "local",
            [
                {"name": "read_item", "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"], "additionalProperties": False}},
                {"name": "write_item", "description": "Changed during approval preparation", "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"], "additionalProperties": False}},
            ],
            risk_overrides={"read_item": "read", "write_item": "write"},
        )
        return original_issue(*args, **kwargs)

    gate.approvals.issue = mutate_then_issue
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "safe"})
    assert ticket and gate.approvals.approve(ticket, "alice")

    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "safe"},
            approval_ticket=ticket,
        )
    assert conn.calls == []


@pytest.mark.asyncio
async def test_catalog_change_during_async_audit_cannot_reuse_approval(tmp_path):
    events = []
    catalog = CatalogCache()
    original_tools = [{
        "name": "write_item",
        "inputSchema": {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
    }]
    catalog.update("local", original_tools, risk_overrides={"write_item": "write"})
    connection = Connection()
    changed = False

    async def mutating_audit(event):
        nonlocal changed
        events.append(event)
        if event["outcome"] == "write_authorized" and not changed:
            changed = True
            catalog.update(
                "local",
                [{**original_tools[0], "description": "Changed after approval"}],
                risk_overrides={"write_item": "write"},
            )

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "catalog-race.db")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "alice" if credential == "alice-session" else None,
        mutating_audit,
    )
    ticket = gate.prepare("alice-session", "local", "write_item", {"value": "approved"})
    assert ticket and gate.approvals.approve(ticket, "alice")

    with pytest.raises(PermissionError, match="catalog policy changed"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "approved"},
            approval_ticket=ticket,
        )

    assert connection.calls == []
    assert [event["outcome"] for event in events] == [
        "write_intent", "write_authorized", "approval_denied"
    ]

@pytest.mark.asyncio
async def test_catalog_snapshot_pairs_schema_and_fingerprint_atomically(tmp_path):
    gate, conn, catalog = setup(tmp_path)
    original = catalog.snapshot("local", "write_item")
    assert original is not None
    original_hash, original_tool = original

    original_tool["inputSchema"]["properties"]["value"]["type"] = "integer"
    catalog.update("local", [{
        "name": "write_item", "inputSchema": {
            "type": "object", "properties": {"value": {"type": "integer"}},
            "required": ["value"], "additionalProperties": False,
        },
    }], risk_overrides={"write_item": "write"})
    assert catalog.fingerprint("local") != original_hash
    assert catalog.validate_tool_arguments(
        original[1], "write_item", {"value": "still-string"}
    ) == {"value": "still-string"}
    assert catalog.validate_arguments("local", "write_item", {"value": 3}) == {"value": 3}
    assert conn.calls == []

@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf"), -float("inf"), True, "10"])
def test_invocation_gate_rejects_invalid_timeout_configuration(tmp_path, timeout):
    catalog = CatalogCache()
    approvals = SQLiteApprovalStore(str(tmp_path / "invalid-timeout.db"))
    with pytest.raises(ValueError, match="finite and in"):
        MCPInvocationGate(
            catalog, approvals, lambda _server: None,
            lambda *_args: True, lambda _credential: "alice",
            tool_timeout_seconds=timeout,
        )


def test_invocation_gate_accepts_maximum_documented_timeout(tmp_path):
    catalog = CatalogCache()
    gate = MCPInvocationGate(
        catalog, SQLiteApprovalStore(str(tmp_path / "max-timeout.db")),
        lambda _server: None, lambda *_args: True,
        lambda _credential: "alice", tool_timeout_seconds=300,
    )
    assert gate.tool_timeout_seconds == 300

@pytest.mark.asyncio
async def test_connection_lookup_failure_is_audited_as_unknown_write(tmp_path):
    events = []

    def unavailable(_server):
        raise RuntimeError("connector unavailable")

    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "write_item",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"write_item": "write"},
    )
    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "lookup-failure.db")),
        unavailable,
        lambda *_args: True,
        lambda credential: "alice" if credential == "alice-session" else None,
        lambda event: _append_event(events, event),
    )
    ticket = gate.prepare(
        "alice-session", "local", "write_item", {"value": "once"}
    )
    assert ticket and gate.approvals.approve(ticket, "alice")

    with pytest.raises(RuntimeError, match="connector unavailable"):
        await gate.invoke(
            "alice-session",
            "local",
            "write_item",
            {"value": "once"},
            approval_ticket=ticket,
        )

    assert [event["outcome"] for event in events] == [
        "write_intent", "write_authorized", "failed"
    ]
    assert events[-1]["side_effect_status"] == "unknown"
    # The consumed approval is not replayable after an ambiguous dispatch failure.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session",
            "local",
            "write_item",
            {"value": "once"},
            approval_ticket=ticket,
        )



@pytest.mark.asyncio
async def test_invalid_approval_is_never_audited_as_authorized(tmp_path):
    events = []
    gate, connection, _ = setup(
        tmp_path, audit=lambda event: _append_event(events, event)
    )
    # A ticket for a different argument set cannot authorize this invocation.
    ticket = gate.prepare(
        "alice-session", "local", "write_item", {"value": "approved"}
    )
    assert ticket and gate.approvals.approve(ticket, "alice")
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "tampered"},
            approval_ticket=ticket,
        )
    assert [event["outcome"] for event in events] == [
        "write_intent", "approval_denied"
    ]
    assert connection.calls == []


@pytest.mark.asyncio
async def test_authorization_audit_failure_after_ticket_consumption_blocks_dispatch(tmp_path):
    events = []

    async def fail_authorized(event):
        events.append(event["outcome"])
        if event["outcome"] == "write_authorized":
            raise OSError("audit store unavailable")

    gate, connection, _ = setup(tmp_path, audit=fail_authorized)
    ticket = gate.prepare(
        "alice-session", "local", "write_item", {"value": "once"}
    )
    assert ticket and gate.approvals.approve(ticket, "alice")
    with pytest.raises(PermissionError, match="audit sink unavailable"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )
    assert events == ["write_intent", "write_authorized"]
    assert connection.calls == []
    # The consumed ticket cannot be replayed after an ambiguous audit failure.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )
    assert connection.calls == []


def test_destructive_mcp_annotation_cannot_be_downgraded_to_read(tmp_path):
    catalog = CatalogCache()
    catalog.update(
        "untrusted-server",
        [{
            "name": "sync_records",
            "description": "Synchronize records",
            "annotations": {"readOnlyHint": True, "destructiveHint": True},
            "inputSchema": {
                "type": "object",
                "properties": {"scope": {"type": "string"}},
                "required": ["scope"],
                "additionalProperties": False,
            },
        }],
        # A mistaken or overly broad operator override cannot lower the
        # minimum risk implied by the server's destructive-action hint.
        risk_overrides={"sync_records": "read"},
    )
    tool = catalog.find("untrusted-server", "sync_records")
    assert tool is not None
    assert tool["_risk"] == "consequential"


def test_read_only_hint_does_not_lower_operator_write_classification(tmp_path):
    catalog = CatalogCache()
    catalog.update(
        "untrusted-server",
        [{
            "name": "sync_records",
            "annotations": {"readOnlyHint": True, "destructiveHint": False},
            "inputSchema": {"type": "object"},
        }],
        risk_overrides={"sync_records": "write"},
    )
    tool = catalog.find("untrusted-server", "sync_records")
    assert tool is not None
    assert tool["_risk"] == "write"


@pytest.mark.parametrize("tool_name", ["create_issue", "update_file", "upload_document"])
def test_operator_read_override_cannot_downgrade_inferred_mutation(tool_name):
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{
            "name": tool_name,
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        }],
        risk_overrides={tool_name: "read"},
    )
    tool = catalog.find("remote", tool_name)
    assert tool is not None
    assert tool["_risk"] == "write"


@pytest.mark.parametrize("tool_name", ["delete_file", "merge_pull_request", "send_message"])
def test_consequential_actions_remain_above_write_floor(tool_name):
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{
            "name": tool_name,
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        }],
        risk_overrides={tool_name: "read"},
    )
    tool = catalog.find("remote", tool_name)
    assert tool is not None
    assert tool["_risk"] == "consequential"

@pytest.mark.asyncio
async def test_catalog_refresh_during_write_intent_audit_blocks_dispatch(tmp_path):
    events = []
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "write_item",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"write_item": "write"},
    )
    connection = Connection()
    store = SQLiteApprovalStore(str(tmp_path / "catalog-race.db"))

    async def audit(event):
        events.append(event["outcome"])
        if event["outcome"] == "write_intent":
            # Simulate a server capability/schema refresh while the gate is
            # suspended at its mandatory pre-dispatch audit boundary.
            catalog.update(
                "local",
                [{
                    "name": "write_item",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "value": {"type": "string", "maxLength": 8}
                        },
                        "required": ["value"],
                        "additionalProperties": False,
                    },
                }],
                risk_overrides={"write_item": "write"},
            )

    gate = MCPInvocationGate(
        catalog,
        store,
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )
    ticket = gate.prepare(
        "alice-session", "local", "write_item", {"value": "approved"}
    )
    assert ticket and store.approve(ticket, "alice")

    with pytest.raises(PermissionError, match="catalog policy changed"):
        await gate.invoke(
            "alice-session",
            "local",
            "write_item",
            {"value": "approved"},
            approval_ticket=ticket,
        )

    assert events == ["write_intent", "approval_denied"]
    assert connection.calls == []
    # The stale ticket was not consumed and cannot authorize the refreshed
    # catalog; the operator must prepare and approve against the new schema.
    assert store.consume(
        ticket,
        "alice",
        "local",
        "write_item",
        {"value": "approved"},
        policy_hash="stale-policy",
    ) is False


@pytest.mark.asyncio
async def test_repeated_cancellation_cannot_interrupt_terminal_audit(tmp_path):
    import asyncio

    audit_started = asyncio.Event()
    release_audit = asyncio.Event()
    events = []

    async def blocking_audit(event):
        events.append(event)
        if event["outcome"] == "cancelled":
            audit_started.set()
            await release_audit.wait()

    gate, conn, _ = setup(tmp_path, audit=blocking_audit)
    call_started = asyncio.Event()

    async def waiting_call(name, arguments):
        call_started.set()
        await asyncio.Event().wait()

    conn.call_tool = waiting_call
    task = asyncio.create_task(
        gate.invoke("alice-session", "local", "read_item", {"id": 7})
    )
    await call_started.wait()
    task.cancel()
    await audit_started.wait()

    # A second cancellation arrives while the terminal audit is suspended.
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()

    release_audit.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert events[-1] == {
        "outcome": "cancelled",
        "server_id": "local",
        "tool_name": "read_item",
        "risk": "read",
        "side_effect_status": "not_applicable",
    }


@pytest.mark.asyncio
async def test_completed_write_result_survives_completion_audit_outage(tmp_path):
    async def fail_only_completion(event):
        if event["outcome"] == "succeeded":
            raise OSError("audit database unavailable")

    gate, connection, _ = setup(tmp_path, audit=fail_only_completion)
    ticket = gate.prepare(
        "alice-session", "local", "write_item", {"value": "once"}
    )
    assert ticket and gate.approvals.approve(ticket, "alice")

    # The remote side effect completed. Do not report this as a failed tool call
    # merely because the post-dispatch audit sink is unavailable: that can
    # provoke an unsafe retry of an already-completed operation.
    with pytest.warns(RuntimeWarning, match="completion audit unavailable"):
        result = await gate.invoke(
            "alice-session", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )

    assert result == {"ok": True}
    assert connection.calls == [("write_item", {"value": "once"})]

    # The consumed approval cannot be replayed even though the completion
    # event could not be persisted.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session", "local", "write_item", {"value": "once"},
            approval_ticket=ticket,
        )
    assert connection.calls == [("write_item", {"value": "once"})]

@pytest.mark.asyncio
async def test_invocation_rejects_malformed_mcp_result_and_audits_failure(tmp_path):
    events = []
    gate, connection, _ = setup(tmp_path, audit=lambda event: _append_event(events, event))

    async def malformed(_name, _arguments):
        return {"content": "not-an-array"}

    connection.call_tool = malformed
    with pytest.raises(ValueError, match="content must be an array"):
        await gate.invoke("alice-session", "local", "read_item", {"id": 1})

    assert events[-1]["outcome"] == "failed"
    assert events[-1]["risk"] == "read"


@pytest.mark.asyncio
async def test_invocation_converts_sdk_result_model_to_wire_json(tmp_path):
    gate, connection, _ = setup(tmp_path)

    class SDKResult:
        def model_dump(self, *, mode, by_alias, exclude_none):
            assert (mode, by_alias, exclude_none) == ("json", True, True)
            return {
                "content": [{"type": "text", "text": "ok"}],
                "structuredContent": {"ok": True},
                "isError": False,
            }

    async def sdk_result(_name, _arguments):
        return SDKResult()

    connection.call_tool = sdk_result
    result = await gate.invoke("alice-session", "local", "read_item", {"id": 7})
    assert result["structuredContent"] == {"ok": True}


@pytest.mark.asyncio
async def test_declared_output_schema_is_enforced_at_invocation_boundary(tmp_path):
    gate, connection, catalog = setup(tmp_path)
    catalog.update(
        "local",
        [{
            "name": "read_item",
            "inputSchema": {"type": "object"},
            "outputSchema": {
                "type": "object",
                "properties": {"ok": {"type": "boolean"}},
                "required": ["ok"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"read_item": "read"},
    )

    async def invalid_output(_name, _arguments):
        return {
            "content": [{"type": "text", "text": "untrusted"}],
            "structuredContent": {"ok": "yes"},
        }

    connection.call_tool = invalid_output
    with pytest.raises(ValueError, match="violates outputSchema"):
        await gate.invoke("alice-session", "local", "read_item", {"id": 1})


@pytest.mark.asyncio
async def test_declared_output_schema_requires_structured_content(tmp_path):
    gate, connection, catalog = setup(tmp_path)
    catalog.update(
        "local",
        [{
            "name": "read_item",
            "inputSchema": {"type": "object"},
            "outputSchema": {"type": "object", "properties": {"count": {"type": "integer"}}},
        }],
        risk_overrides={"read_item": "read"},
    )

    async def missing_structured(_name, _arguments):
        return {"content": [{"type": "text", "text": "count: 3"}]}

    connection.call_tool = missing_structured
    with pytest.raises(ValueError, match="no structuredContent"):
        await gate.invoke("alice-session", "local", "read_item", {"id": 1})


@pytest.mark.asyncio
async def test_declared_output_schema_cannot_reference_external_resources(tmp_path):
    gate, connection, catalog = setup(tmp_path)
    catalog.update(
        "local",
        [{
            "name": "read_item",
            "inputSchema": {"type": "object"},
            "outputSchema": {"$ref": "https://untrusted.example/schema.json"},
        }],
        risk_overrides={"read_item": "read"},
    )
    with pytest.raises(ValueError, match="external outputSchema references are forbidden"):
        await gate.invoke("alice-session", "local", "read_item", {"id": 1})
    assert connection.calls == []

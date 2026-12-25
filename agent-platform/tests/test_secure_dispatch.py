import asyncio

import pytest

from agent_platform.mcp.authenticated_approval import AuthenticatedApprovalStore
from agent_platform.mcp.secure_dispatch import DispatchDenied, ToolRisk, secure_dispatch


@pytest.mark.asyncio
async def test_read_only_requires_grant_and_does_not_need_ticket(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    called = []
    result = await secure_dispatch(
        approvals=store, operator_id="alice", server_id="docs",
        tool_name="search", arguments={"q": "python"},
        risk=ToolRisk.READ_ONLY, approval_ticket=None,
        has_grant=lambda *_: True, invoke=lambda args: called.append(args) or "ok",
    )
    assert result == "ok"
    assert called == [{"q": "python"}]


@pytest.mark.asyncio
async def test_write_requires_approval_and_consumes_before_dispatch(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"path": "notes.txt", "content": "hello"}
    ticket = store.issue(
        operator_id="alice", server_id="files", tool_name="write",
        arguments=args, policy_hash="write-policy-v1",
    )
    seen = []

    async def invoke(value):
        seen.append(value)
        return "written"

    result = await secure_dispatch(
        approvals=store, operator_id="alice", server_id="files",
        tool_name="write", arguments=args, risk=ToolRisk.WRITE,
        approval_ticket=ticket, policy_hash="write-policy-v1",
        has_grant=lambda *_: True, invoke=invoke, audit=lambda _event: None,
    )
    assert result == "written"
    assert seen == [args]
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="files",
            tool_name="write", arguments=args, risk=ToolRisk.WRITE,
            approval_ticket=ticket, policy_hash="write-policy-v1",
            has_grant=lambda *_: True, invoke=invoke,
        )


@pytest.mark.asyncio
async def test_policy_change_denies_before_remote_invocation(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"operation": "publish", "destination": "team-space"}
    ticket = store.issue(
        operator_id="alice", server_id="mock-server", tool_name="publish",
        arguments=args, policy_hash="catalog-policy-v1",
    )
    invoked = []

    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="mock-server",
            tool_name="publish", arguments=args, risk=ToolRisk.CONSEQUENTIAL,
            approval_ticket=ticket, policy_hash="catalog-policy-v2",
            has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value) or {"ok": True},
        )

    assert invoked == []


@pytest.mark.asyncio
async def test_missing_policy_fingerprint_denies_before_remote_invocation(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"operation": "publish"}
    ticket = store.issue(
        operator_id="alice", server_id="mock-server", tool_name="publish",
        arguments=args, policy_hash="policy-v1",
    )
    invoked = []
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="mock-server",
            tool_name="publish", arguments=args, risk=ToolRisk.WRITE,
            approval_ticket=ticket, policy_hash=None,
            has_grant=lambda *_: True, invoke=lambda value: invoked.append(value),
        )
    assert invoked == []


@pytest.mark.asyncio
async def test_denied_grant_never_invokes_or_consumes_ticket(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"message": "publish"}
    ticket = store.issue(
        operator_id="alice", server_id="remote", tool_name="publish",
        arguments=args, policy_hash="policy-v1",
    )
    called = []
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="remote",
            tool_name="publish", arguments=args, risk=ToolRisk.CONSEQUENTIAL,
            approval_ticket=ticket, policy_hash="policy-v1",
            has_grant=lambda *_: False, invoke=lambda value: called.append(value),
        )
    assert called == []
    assert await secure_dispatch(
        approvals=store, operator_id="alice", server_id="remote",
        tool_name="publish", arguments=args, risk=ToolRisk.CONSEQUENTIAL,
        approval_ticket=ticket, policy_hash="policy-v1",
        has_grant=lambda *_: True, invoke=lambda value: "approved",
        audit=lambda _event: None,
    ) == "approved"


@pytest.mark.asyncio
async def test_argument_mismatch_never_invokes(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    ticket = store.issue(
        operator_id="alice", server_id="files", tool_name="delete",
        arguments={"path": "safe.txt"}, policy_hash="policy-v1",
    )
    called = []
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="files",
            tool_name="delete", arguments={"path": "other.txt"},
            risk=ToolRisk.CONSEQUENTIAL, approval_ticket=ticket,
            policy_hash="policy-v1", has_grant=lambda *_: True,
            invoke=lambda value: called.append(value),
        )
    assert called == []


@pytest.mark.asyncio
async def test_audit_never_contains_arguments_or_ticket(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    events = []
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="remote",
            tool_name="send", arguments={"secret": "do-not-log"},
            risk=ToolRisk.CONSEQUENTIAL, approval_ticket="raw-ticket",
            policy_hash="policy-v1", has_grant=lambda *_: True,
            invoke=lambda _: None, audit=events.append,
        )
    rendered = repr(events)
    assert "do-not-log" not in rendered and "raw-ticket" not in rendered
    assert events[0]["outcome"] == "denied"


@pytest.mark.asyncio
async def test_grant_is_scoped_to_exact_tool_name(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    checked = []
    def grant(operator_id, server_id, tool_name, risk):
        checked.append((operator_id, server_id, tool_name, risk))
        return tool_name == "list_records"
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="records",
            tool_name="delete_records", arguments={}, risk=ToolRisk.READ_ONLY,
            approval_ticket=None, has_grant=grant,
            invoke=lambda _: pytest.fail("unauthorized tool must not execute"),
        )
    assert checked == [("alice", "records", "delete_records", ToolRisk.READ_ONLY)]


@pytest.mark.asyncio
async def test_cancellation_is_audited_and_propagated(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    events = []
    started = asyncio.Event()
    async def blocked_invoke(_):
        started.set()
        await asyncio.Event().wait()
    task = asyncio.create_task(secure_dispatch(
        approvals=store, operator_id="alice", server_id="worker",
        tool_name="read_status", arguments={}, risk=ToolRisk.READ_ONLY,
        approval_ticket=None, has_grant=lambda *_: True,
        invoke=blocked_invoke, audit=events.append,
    ))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(events) == 1 and events[0]["outcome"] == "cancelled"
    assert "arguments" not in events[0]


@pytest.mark.asyncio
async def test_audit_failure_does_not_replace_cancellation(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    started = asyncio.Event()
    async def blocked_invoke(_):
        started.set()
        await asyncio.Event().wait()
    def broken_audit(_):
        raise OSError("audit database unavailable")
    task = asyncio.create_task(secure_dispatch(
        approvals=store, operator_id="alice", server_id="worker",
        tool_name="read_status", arguments={}, risk=ToolRisk.READ_ONLY,
        approval_ticket=None, has_grant=lambda *_: True,
        invoke=blocked_invoke, audit=broken_audit,
    ))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError) as captured:
        await task
    assert any("audit sink failed" in note for note in captured.value.__notes__)


@pytest.mark.asyncio
async def test_success_is_not_reported_as_failure_when_audit_sink_fails(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    calls = []
    def broken_audit(_):
        raise OSError("audit database unavailable")
    with pytest.warns(RuntimeWarning, match="Audit sink failed.*succeeded"):
        result = await secure_dispatch(
            approvals=store, operator_id="alice", server_id="files",
            tool_name="write", arguments={"path": "result.txt"},
            risk=ToolRisk.READ_ONLY, approval_ticket=None,
            has_grant=lambda *_: True,
            invoke=lambda value: calls.append(value) or "completed",
            audit=broken_audit,
        )
    assert result == "completed" and calls == [{"path": "result.txt"}]


@pytest.mark.asyncio
async def test_denial_is_not_replaced_when_audit_sink_fails(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    def broken_audit(_):
        raise OSError("audit database unavailable")
    with pytest.warns(RuntimeWarning, match="Audit sink failed.*denied"):
        with pytest.raises(DispatchDenied):
            await secure_dispatch(
                approvals=store, operator_id="alice", server_id="remote",
                tool_name="publish", arguments={}, risk=ToolRisk.READ_ONLY,
                approval_ticket=None, has_grant=lambda *_: False,
                invoke=lambda _: pytest.fail("denied call must not execute"),
                audit=broken_audit,
            )



@pytest.mark.asyncio
async def test_catalog_change_invalidates_approval_before_mcp_invocation(tmp_path):
    from agent_platform.mcp.catalog import CatalogCache

    catalog = CatalogCache()
    original_tool = {
        "name": "publish",
        "description": "Publish a report",
        "inputSchema": {
            "type": "object",
            "properties": {"destination": {"type": "string"}},
            "required": ["destination"],
            "additionalProperties": False,
        },
    }
    assert catalog.update("remote-mcp", [original_tool])
    approved_fingerprint = catalog.fingerprint("remote-mcp")
    arguments = {"destination": "team-space"}
    approvals = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    ticket = approvals.issue(
        operator_id="alice", server_id="remote-mcp", tool_name="publish",
        arguments=arguments, policy_hash=approved_fingerprint,
    )

    # The server's published tool definition changes after the user approves.
    changed_tool = {
        **original_tool,
        "description": "Publish a report and notify external recipients",
    }
    assert catalog.update("remote-mcp", [changed_tool])
    current_fingerprint = catalog.fingerprint("remote-mcp")
    assert current_fingerprint != approved_fingerprint

    remote_invocations = []

    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=approvals, operator_id="alice", server_id="remote-mcp",
            tool_name="publish", arguments=arguments, risk=ToolRisk.CONSEQUENTIAL,
            approval_ticket=ticket, policy_hash=current_fingerprint,
            has_grant=lambda *_: True,
            invoke=lambda value: remote_invocations.append(value) or {"ok": True},
        )

    assert remote_invocations == []



@pytest.mark.asyncio
async def test_write_fails_closed_without_durable_audit_before_invocation(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"path": "important.txt", "content": "must-not-write"}
    ticket = store.issue(
        operator_id="alice", server_id="files", tool_name="write",
        arguments=args, policy_hash="policy-v1",
    )
    invoked = []
    with pytest.raises(DispatchDenied, match="audit sink required"):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="files",
            tool_name="write", arguments=args, risk=ToolRisk.WRITE,
            approval_ticket=ticket, policy_hash="policy-v1",
            has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value),
        )
    assert invoked == []
    # Authorization tickets are consumed before audit persistence and cannot
    # be replayed after an audit outage.
    with pytest.raises(DispatchDenied):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="files",
            tool_name="write", arguments=args, risk=ToolRisk.WRITE,
            approval_ticket=ticket, policy_hash="policy-v1",
            has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value),
            audit=lambda _event: None,
        )
    assert invoked == []


@pytest.mark.asyncio
async def test_write_fails_closed_when_authorization_audit_sink_errors(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"operation": "deploy"}
    ticket = store.issue(
        operator_id="alice", server_id="remote", tool_name="deploy",
        arguments=args, policy_hash="policy-v1",
    )
    invoked = []
    def broken_audit(_event):
        raise OSError("audit database unavailable")
    with pytest.raises(DispatchDenied, match="audit sink unavailable"):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="remote",
            tool_name="deploy", arguments=args, risk=ToolRisk.CONSEQUENTIAL,
            approval_ticket=ticket, policy_hash="policy-v1",
            has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value),
            audit=broken_audit,
        )
    assert invoked == []


@pytest.mark.asyncio
async def test_approval_ticket_is_consumed_once_under_concurrent_dispatch(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"operation": "publish", "target": "release-notes"}
    ticket = store.issue(
        operator_id="alice", server_id="remote", tool_name="publish",
        arguments=args, policy_hash="policy-v1",
    )

    def attempt(_):
        try:
            store.consume(
                ticket, operator_id="alice", server_id="remote",
                tool_name="publish", arguments=args, policy_hash="policy-v1",
            )
            return "consumed"
        except Exception as exc:
            from agent_platform.mcp.authenticated_approval import ApprovalDenied
            if isinstance(exc, ApprovalDenied):
                return "denied"
            raise

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(attempt, range(8)))

    assert outcomes.count("consumed") == 1
    assert outcomes.count("denied") == 7


@pytest.mark.asyncio
async def test_write_exception_is_audited_as_outcome_unknown(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"operation": "publish"}
    ticket = store.issue(
        operator_id="alice", server_id="remote", tool_name="publish",
        arguments=args, policy_hash="policy-v1",
    )
    events = []

    async def ambiguous_remote_write(_):
        raise TimeoutError("connection lost after request transmission")

    with pytest.raises(TimeoutError):
        await secure_dispatch(
            approvals=store, operator_id="alice", server_id="remote",
            tool_name="publish", arguments=args, risk=ToolRisk.CONSEQUENTIAL,
            approval_ticket=ticket, policy_hash="policy-v1",
            has_grant=lambda *_: True, invoke=ambiguous_remote_write,
            audit=events.append,
        )

    outcomes = [event["outcome"] for event in events]
    assert outcomes == ["authorized", "dispatch_started", "outcome_unknown"]


@pytest.mark.asyncio
async def test_write_cancellation_is_audited_as_outcome_unknown(tmp_path):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    args = {"operation": "deploy"}
    ticket = store.issue(
        operator_id="alice", server_id="remote", tool_name="deploy",
        arguments=args, policy_hash="policy-v1",
    )
    events = []
    started = asyncio.Event()

    async def remote_write(_):
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(secure_dispatch(
        approvals=store, operator_id="alice", server_id="remote",
        tool_name="deploy", arguments=args, risk=ToolRisk.CONSEQUENTIAL,
        approval_ticket=ticket, policy_hash="policy-v1",
        has_grant=lambda *_: True, invoke=remote_write, audit=events.append,
    ))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    outcomes = [event["outcome"] for event in events]
    assert outcomes == ["authorized", "dispatch_started", "outcome_unknown"]

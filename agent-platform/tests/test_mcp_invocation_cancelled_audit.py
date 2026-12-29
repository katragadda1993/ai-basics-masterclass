from __future__ import annotations

import asyncio

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate


class Connection:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def call_tool(self, name: str, arguments: dict[str, object]) -> dict[str, bool]:
        self.calls.append((name, arguments))
        return {"ok": True}


@pytest.mark.asyncio
async def test_cancellation_during_authorized_audit_never_dispatches_or_replays(tmp_path):
    events: list[str] = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "update_record",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"update_record": "write"},
    )

    async def audit(event: dict[str, object]) -> None:
        events.append(str(event["outcome"]))
        if event["outcome"] == "write_authorized":
            raise asyncio.CancelledError

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "approvals.sqlite")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "operator-1" if credential == "trusted-session" else None,
        audit,
    )
    ticket = gate.prepare(
        "trusted-session", "local", "update_record", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "operator-1")

    with pytest.raises(asyncio.CancelledError):
        await gate.invoke(
            "trusted-session", "local", "update_record", {"value": "approved"},
            approval_ticket=ticket,
        )

    assert events == ["write_intent", "write_authorized"]
    assert connection.calls == []

    # The ticket was consumed before the cancellation boundary. It must not
    # be replayable because the caller cannot prove whether dispatch occurred.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "trusted-session", "local", "update_record", {"value": "approved"},
            approval_ticket=ticket,
        )
    assert connection.calls == []


@pytest.mark.asyncio
async def test_cancellation_during_write_intent_audit_keeps_ticket_retryable(tmp_path):
    entered_audit = asyncio.Event()
    events: list[str] = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "update_record",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"update_record": "write"},
    )

    async def blocked_audit(event: dict[str, object]) -> None:
        events.append(str(event["outcome"]))
        if event["outcome"] == "write_intent":
            entered_audit.set()
            await asyncio.Event().wait()

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "intent-cancel.sqlite")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "operator-1" if credential == "trusted-session" else None,
        blocked_audit,
    )
    ticket = gate.prepare(
        "trusted-session", "local", "update_record", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "operator-1")

    invocation = asyncio.create_task(
        gate.invoke(
            "trusted-session", "local", "update_record", {"value": "approved"},
            approval_ticket=ticket,
        )
    )
    await asyncio.wait_for(entered_audit.wait(), timeout=1)
    invocation.cancel()
    with pytest.raises(asyncio.CancelledError):
        await invocation

    assert events == ["write_intent"]
    assert connection.calls == []

    # The intent event was recorded, but approval consumption and dispatch
    # were not reached. Once auditing recovers, the exact ticket can be retried.
    async def recovered_audit(event: dict[str, object]) -> None:
        events.append(str(event["outcome"]))

    gate.audit = recovered_audit
    assert await gate.invoke(
        "trusted-session", "local", "update_record", {"value": "approved"},
        approval_ticket=ticket,
    ) == {"ok": True}
    assert connection.calls == [("update_record", {"value": "approved"})]
    assert events == [
        "write_intent",
        "write_intent",
        "write_authorized",
        "succeeded",
    ]


@pytest.mark.asyncio
async def test_cancellation_during_completion_audit_finishes_audit_before_propagating(tmp_path):
    completion_audit_entered = asyncio.Event()
    release_completion_audit = asyncio.Event()
    events: list[str] = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "update_record",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"update_record": "write"},
    )

    async def audit(event: dict[str, object]) -> None:
        outcome = str(event["outcome"])
        if outcome == "succeeded":
            completion_audit_entered.set()
            await release_completion_audit.wait()
        events.append(outcome)

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "completion-cancel.sqlite")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "operator-1" if credential == "trusted-session" else None,
        audit,
    )
    ticket = gate.prepare(
        "trusted-session", "local", "update_record", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "operator-1")

    invocation = asyncio.create_task(
        gate.invoke(
            "trusted-session", "local", "update_record", {"value": "approved"},
            approval_ticket=ticket,
        )
    )
    await asyncio.wait_for(completion_audit_entered.wait(), timeout=1)
    assert connection.calls == [("update_record", {"value": "approved"})]

    invocation.cancel()
    release_completion_audit.set()
    with pytest.raises(asyncio.CancelledError):
        await invocation

    # The side effect completed before cancellation. The completion audit must
    # finish and remain truthful even though the caller receives cancellation.
    assert events == ["write_intent", "write_authorized", "succeeded"]
    assert connection.calls == [("update_record", {"value": "approved"})]

@pytest.mark.asyncio
async def test_repeated_cancellation_does_not_abandon_completion_audit(tmp_path):
    completion_audit_entered = asyncio.Event()
    release_completion_audit = asyncio.Event()
    events: list[str] = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "update_record",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"update_record": "write"},
    )

    async def audit(event: dict[str, object]) -> None:
        outcome = str(event["outcome"])
        if outcome == "succeeded":
            completion_audit_entered.set()
            await release_completion_audit.wait()
        events.append(outcome)

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "repeated-cancel.sqlite")),
        lambda _server: connection,
        lambda *_args: True,
        lambda credential: "operator-1" if credential == "trusted-session" else None,
        audit,
    )
    ticket = gate.prepare(
        "trusted-session", "local", "update_record", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "operator-1")

    invocation = asyncio.create_task(
        gate.invoke(
            "trusted-session", "local", "update_record", {"value": "approved"},
            approval_ticket=ticket,
        )
    )
    await asyncio.wait_for(completion_audit_entered.wait(), timeout=1)
    assert connection.calls == [("update_record", {"value": "approved"})]

    invocation.cancel()
    await asyncio.sleep(0)
    invocation.cancel()
    await asyncio.sleep(0)
    release_completion_audit.set()

    with pytest.raises(asyncio.CancelledError):
        await invocation

    assert events == ["write_intent", "write_authorized", "succeeded"]
    assert connection.calls == [("update_record", {"value": "approved"})]


@pytest.mark.asyncio
async def test_cancelled_terminal_audit_does_not_replace_transport_cancellation(tmp_path):
    import warnings

    catalog = CatalogCache()
    catalog.update(
        "local",
        [{
            "name": "read_record",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        }],
        risk_overrides={"read_record": "read"},
    )

    async def cancelled_audit(_event: dict[str, object]) -> None:
        raise asyncio.CancelledError

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "terminal-audit-cancel.sqlite")),
        lambda _server: Connection(),
        lambda *_args: True,
        lambda credential: "operator-1" if credential == "trusted-session" else None,
        cancelled_audit,
    )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await gate._record_terminal(
            "cancelled",
            "local",
            "read_record",
            "read",
            side_effect_status="not_applicable",
        )

    assert any(
        issubclass(item.category, RuntimeWarning)
        and "terminal audit task was cancelled" in str(item.message)
        for item in caught
    )

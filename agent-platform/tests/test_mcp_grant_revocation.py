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
        return {"ok": True}


@pytest.mark.asyncio
async def test_revoked_grant_after_authorization_audit_blocks_dispatch(tmp_path):
    granted = True
    events = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "remote",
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

    async def audit(event):
        nonlocal granted
        events.append(event["outcome"])
        if event["outcome"] == "write_authorized":
            # Simulate an operator revoking access while the mandatory
            # authorization audit write is suspended.
            granted = False

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "revoked-grant.db")),
        lambda _server: connection,
        lambda *_args: granted,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )
    ticket = gate.prepare(
        "alice-session", "remote", "write_item", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "alice")

    with pytest.raises(PermissionError, match="grant was revoked before dispatch"):
        await gate.invoke(
            "alice-session",
            "remote",
            "write_item",
            {"value": "approved"},
            approval_ticket=ticket,
        )

    assert connection.calls == []
    assert events == ["write_intent", "write_authorized", "denied"]
    # Approval is single-use even when a grant is revoked after authorization.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session",
            "remote",
            "write_item",
            {"value": "approved"},
            approval_ticket=ticket,
        )



@pytest.mark.asyncio
async def test_revoked_grant_during_connection_lookup_blocks_scheduled_dispatch(tmp_path):
    granted = True
    events = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "remote",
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

    async def audit(event):
        events.append(event["outcome"])

    def connection_for(_server):
        nonlocal granted
        # Simulate permission revocation after the gate's preflight check but
        # before asyncio.wait_for starts the scheduled dispatch coroutine.
        granted = False
        return connection

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "lookup-revocation.db")),
        connection_for,
        lambda *_args: granted,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )
    ticket = gate.prepare(
        "alice-session", "remote", "write_item", {"value": "approved"}
    )
    assert ticket is not None
    assert gate.approvals.approve(ticket, "alice")

    with pytest.raises(PermissionError, match="revoked before transport dispatch"):
        await gate.invoke(
            "alice-session",
            "remote",
            "write_item",
            {"value": "approved"},
            approval_ticket=ticket,
        )

    assert connection.calls == []
    assert events == ["write_intent", "write_authorized", "denied"]



@pytest.mark.asyncio
async def test_transport_permission_error_is_not_misclassified_as_local_grant_denial(tmp_path):
    events = []

    class DeniedByRemote(Connection):
        async def call_tool(self, name, arguments):
            raise PermissionError("remote server rejected this request")

    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{
            "name": "read_item",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        }],
    )

    async def audit(event):
        events.append(event["outcome"])

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "remote-permission-error.db")),
        lambda _server: DeniedByRemote(),
        lambda *_args: True,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )

    with pytest.raises(PermissionError, match="remote server rejected"):
        await gate.invoke("alice-session", "remote", "read_item", {})

    assert events == ["failed"]

@pytest.mark.parametrize("grant_result", [1, "yes", [True], {"granted": True}])
@pytest.mark.asyncio
async def test_truthy_non_boolean_grant_result_fails_closed(tmp_path, grant_result):
    events = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{
            "name": "read_item",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        }],
    )

    async def audit(event):
        events.append(event["outcome"])

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "non-boolean-grant.db")),
        lambda _server: connection,
        lambda *_args: grant_result,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )

    with pytest.raises(PermissionError, match="no grant"):
        await gate.invoke("alice-session", "remote", "read_item", {})

    assert connection.calls == []
    assert events == ["denied"]


@pytest.mark.asyncio
async def test_revoked_read_grant_during_connection_lookup_blocks_scheduled_dispatch(tmp_path):
    """Read-only calls must recheck grants after lazy connection resolution too."""
    granted = True
    events = []
    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{
            "name": "read_item",
            "inputSchema": {
                "type": "object",
                "properties": {"key": {"type": "string"}},
                "required": ["key"],
                "additionalProperties": False,
            },
        }],
    )

    async def audit(event):
        events.append(event["outcome"])

    def connection_for(_server):
        nonlocal granted
        # Revoke after the initial grant check but before the scheduled
        # dispatch coroutine gets control.
        granted = False
        return connection

    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "read-revocation.db")),
        connection_for,
        lambda *_args: granted,
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )

    with pytest.raises(PermissionError, match="revoked before transport dispatch"):
        await gate.invoke(
            "alice-session", "remote", "read_item", {"key": "record-1"}
        )

    assert connection.calls == []
    assert events == ["denied"]

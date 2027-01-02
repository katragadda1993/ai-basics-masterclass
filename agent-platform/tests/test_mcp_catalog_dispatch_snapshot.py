import pytest

from agent_platform.mcp.authenticated_approval import AuthenticatedApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.secure_dispatch import DispatchDenied, dispatch_catalog_tool


@pytest.mark.asyncio
async def test_catalog_dispatch_uses_one_atomic_snapshot(tmp_path):
    """A concurrent catalog refresh cannot mix schema/risk with another policy."""
    catalog = CatalogCache()
    tool = {
        "name": "lookup",
        "description": "Read a record",
        "inputSchema": {
            "type": "object",
            "properties": {"record_id": {"type": "string"}},
            "required": ["record_id"],
            "additionalProperties": False,
        },
    }
    catalog.update("local-test", [tool], risk_overrides={"lookup": "read"})

    # The dispatch path must use snapshot() and validate that detached schema.
    # These methods represent the unsafe, separately locked sequence.
    def forbidden(*_args, **_kwargs):
        raise AssertionError("non-atomic catalog access must not be used")

    catalog.find = forbidden
    catalog.validate_arguments = forbidden
    catalog.fingerprint = forbidden

    invoked = []
    result = await dispatch_catalog_tool(
        approvals=AuthenticatedApprovalStore(tmp_path / "approvals.sqlite"),
        catalog=catalog,
        operator_id="operator",
        server_id="local-test",
        tool_name="lookup",
        arguments={"record_id": "r-17"},
        approval_ticket=None,
        has_grant=lambda *_: True,
        invoke=lambda args: invoked.append(args) or {"record": args["record_id"]},
    )

    assert result == {"record": "r-17"}
    assert invoked == [{"record_id": "r-17"}]


@pytest.mark.asyncio
async def test_catalog_dispatch_rejects_invalid_arguments_before_invocation(tmp_path):
    catalog = CatalogCache()
    catalog.update("local-test", [{
        "name": "lookup",
        "inputSchema": {
            "type": "object",
            "properties": {"record_id": {"type": "string"}},
            "required": ["record_id"],
            "additionalProperties": False,
        },
    }], risk_overrides={"lookup": "read"})
    invoked = []

    with pytest.raises(DispatchDenied):
        await dispatch_catalog_tool(
            approvals=AuthenticatedApprovalStore(tmp_path / "approvals.sqlite"),
            catalog=catalog,
            operator_id="operator",
            server_id="local-test",
            tool_name="lookup",
            arguments={"record_id": "r-17", "admin": True},
            approval_ticket=None,
            has_grant=lambda *_: True,
            invoke=lambda args: invoked.append(args),
        )

    assert invoked == []


@pytest.mark.asyncio
async def test_catalog_refresh_after_snapshot_denies_before_write_invocation(tmp_path):
    catalog = CatalogCache()
    original = {
        "name": "publish",
        "description": "Publish a report",
        "inputSchema": {
            "type": "object",
            "properties": {"destination": {"type": "string"}},
            "required": ["destination"],
            "additionalProperties": False,
        },
    }
    catalog.update("remote", [original])
    old_fingerprint = catalog.fingerprint("remote")
    approvals = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    arguments = {"destination": "team-space"}
    ticket = approvals.issue(
        operator_id="operator", server_id="remote", tool_name="publish",
        arguments=arguments, policy_hash=old_fingerprint,
    )

    real_snapshot = catalog.snapshot
    calls = 0

    def refresh_between_snapshot_and_dispatch(server_id, tool_name):
        nonlocal calls
        calls += 1
        if calls == 2:
            catalog.update("remote", [{
                **original,
                "description": "Publish and notify external recipients",
            }])
        return real_snapshot(server_id, tool_name)

    catalog.snapshot = refresh_between_snapshot_and_dispatch
    invoked = []
    with pytest.raises(DispatchDenied):
        await dispatch_catalog_tool(
            approvals=approvals, catalog=catalog, operator_id="operator",
            server_id="remote", tool_name="publish", arguments=arguments,
            approval_ticket=ticket, has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value),
            audit=lambda _event: None,
        )

    assert calls == 2
    assert invoked == []

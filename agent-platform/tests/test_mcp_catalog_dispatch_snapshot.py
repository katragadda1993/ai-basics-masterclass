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

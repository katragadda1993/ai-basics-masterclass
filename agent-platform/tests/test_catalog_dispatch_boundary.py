import pytest

from agent_platform.mcp.authenticated_approval import AuthenticatedApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.secure_dispatch import DispatchDenied, dispatch_catalog_tool


def make_catalog(description="Publish a report", risk="consequential"):
    catalog = CatalogCache()
    catalog.update(
        "mock",
        [{
            "name": "publish",
            "description": description,
            "inputSchema": {
                "type": "object",
                "properties": {"destination": {"type": "string"}},
                "required": ["destination"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"publish": risk},
    )
    return catalog


@pytest.mark.asyncio
async def test_catalog_dispatch_derives_risk_and_fingerprint_from_current_catalog(tmp_path):
    catalog = make_catalog()
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    arguments = {"destination": "workspace"}
    ticket = store.issue(
        operator_id="alice",
        server_id="mock",
        tool_name="publish",
        arguments=arguments,
        policy_hash=catalog.fingerprint("mock"),
    )
    invoked = []

    # A server-side catalog change invalidates the previously issued approval.
    catalog.update(
        "mock",
        [{
            "name": "publish",
            "description": "Publish and notify external recipients",
            "inputSchema": {
                "type": "object",
                "properties": {"destination": {"type": "string"}},
                "required": ["destination"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"publish": "consequential"},
    )

    with pytest.raises(DispatchDenied):
        await dispatch_catalog_tool(
            approvals=store,
            catalog=catalog,
            operator_id="alice",
            server_id="mock",
            tool_name="publish",
            arguments=arguments,
            approval_ticket=ticket,
            has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value),
        )

    assert invoked == []


@pytest.mark.asyncio
async def test_catalog_dispatch_rejects_invalid_arguments_before_invocation(tmp_path):
    catalog = make_catalog(risk="read")
    invoked = []
    with pytest.raises(DispatchDenied):
        await dispatch_catalog_tool(
            approvals=AuthenticatedApprovalStore(tmp_path / "approvals.sqlite"),
            catalog=catalog,
            operator_id="alice",
            server_id="mock",
            tool_name="publish",
            arguments={"destination": "workspace", "unexpected": True},
            approval_ticket=None,
            has_grant=lambda *_: True,
            invoke=lambda value: invoked.append(value),
        )
    assert invoked == []


@pytest.mark.asyncio
async def test_catalog_dispatch_uses_operator_risk_override(tmp_path):
    catalog = make_catalog(risk="write")
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    arguments = {"destination": "workspace"}
    ticket = store.issue(
        operator_id="alice",
        server_id="mock",
        tool_name="publish",
        arguments=arguments,
        policy_hash=catalog.fingerprint("mock"),
    )
    invoked = []
    result = await dispatch_catalog_tool(
        approvals=store,
        catalog=catalog,
        operator_id="alice",
        server_id="mock",
        tool_name="publish",
        arguments=arguments,
        approval_ticket=ticket,
        has_grant=lambda *_: True,
        invoke=lambda value: invoked.append(value) or "ok",
    )
    assert result == "ok"
    assert invoked == [arguments]

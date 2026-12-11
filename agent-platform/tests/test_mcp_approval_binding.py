

@pytest.mark.asyncio
async def test_approval_is_invalidated_when_catalog_changes(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "x"}
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport)
    assert pending.approval_id

    changed = schema()
    changed["description"] = "A changed capability definition"
    host._catalog.update("local", [changed])
    result = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport, approval_id=pending.approval_id)

    assert result.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_approval_is_bound_to_locally_assigned_risk(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "x"}
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport)
    assert pending.approval_id

    escalated = ToolGrant("local", "read_item", ToolRisk.CONSEQUENTIAL, allow_consequential=True)
    result = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=escalated, transport=transport, approval_id=pending.approval_id)

    assert result.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0

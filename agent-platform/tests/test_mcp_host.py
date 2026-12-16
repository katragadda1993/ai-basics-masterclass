from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRisk


def schema() -> dict[str, Any]:
    return {
        "name": "read_item",
        "inputSchema": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
            "additionalProperties": False,
        },
    }


class FakeTransport:
    def __init__(self, result: Any = None) -> None:
        self.result = result if result is not None else {"content": [{"type": "text", "text": "ok"}]}
        self.calls = 0
        self.last_arguments: dict[str, Any] | None = None

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        self.calls += 1
        self.last_arguments = arguments
        return self.result


@pytest.fixture
def setup() -> tuple[MCPHost, ToolGrant]:
    catalog = CatalogCache()
    catalog.update("local", [schema()])
    return MCPHost(catalog), ToolGrant("local", "read_item", ToolRisk.READ, allow_read=True)


@pytest.mark.asyncio
async def test_read_invocation_validates_then_calls(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    result = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=grant, transport=transport)
    assert result.decision is Decision.ALLOW
    assert transport.calls == 1


@pytest.mark.asyncio
async def test_missing_grant_denies_without_call(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    transport = FakeTransport()
    result = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=None, transport=transport)
    assert result.decision is Decision.DENY
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_invalid_arguments_never_reach_transport(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    with pytest.raises(ValueError, match="Invalid arguments"):
        await host.invoke(server_id="local", tool_name="read_item", arguments={"key": 7}, grant=grant, transport=transport)
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_write_approval_ticket_is_exact_and_single_use(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "x"}
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport)
    assert pending.decision is Decision.REQUIRE_APPROVAL
    assert pending.approval_id
    assert transport.calls == 0
    assert not await host.approve("not-a-real-ticket")
    assert await host.approve(pending.approval_id)
    approved = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport, approval_id=pending.approval_id)
    assert approved.decision is Decision.ALLOW
    replay = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport, approval_id=pending.approval_id)
    assert replay.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 1


@pytest.mark.asyncio
async def test_concurrent_replay_dispatches_at_most_once(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "race"}
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport)
    assert pending.approval_id
    assert await host.approve(pending.approval_id)
    results = await asyncio.gather(*[
        host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport, approval_id=pending.approval_id)
        for _ in range(8)
    ])
    assert transport.calls == 1
    assert sum(item.decision is Decision.ALLOW for item in results) == 1
    assert sum(item.decision is Decision.REQUIRE_APPROVAL for item in results) == 7


@pytest.mark.asyncio
async def test_approval_ticket_is_bound_to_arguments(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "first"}, grant=write, transport=transport)
    assert pending.approval_id
    assert await host.approve(pending.approval_id)
    result = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "second"}, grant=write, transport=transport, approval_id=pending.approval_id)
    assert result.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_disabled_grant_denies(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    result = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=replace(grant, enabled=False), transport=transport)
    assert result.decision is Decision.DENY
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_malformed_non_json_result_is_rejected(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    with pytest.raises(ValueError, match="non-JSON"):
        await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=grant, transport=FakeTransport(object()))


@pytest.mark.asyncio
async def test_oversized_result_is_rejected(setup: tuple[MCPHost, ToolGrant]) -> None:
    catalog = CatalogCache()
    catalog.update("local", [schema()])
    host = MCPHost(catalog, max_result_bytes=20)
    grant = ToolGrant("local", "read_item", ToolRisk.READ, allow_read=True)
    with pytest.raises(ValueError, match="size limit"):
        await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=grant, transport=FakeTransport({"long": "x" * 50}))


@pytest.mark.asyncio
async def test_untrusted_text_is_size_bounded(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    with pytest.raises(ValueError, match="size limit"):
        await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=grant, transport=FakeTransport({"content": [{"type": "text", "text": "z" * 20_001}]}))


@pytest.mark.asyncio
async def test_expired_approval_ticket_cannot_dispatch(setup: tuple[MCPHost, ToolGrant], monkeypatch: pytest.MonkeyPatch) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=write, transport=transport)
    assert pending.approval_id
    import agent_platform.mcp.host as host_module
    monkeypatch.setattr(host_module.time, "monotonic", lambda: 10_000_000.0)
    assert not await host.approve(pending.approval_id)
    expired = await host.invoke(server_id="local", tool_name="read_item", arguments={"key": "x"}, grant=write, transport=transport, approval_id=pending.approval_id)
    assert expired.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0


def test_approval_ttl_configuration_is_bounded() -> None:
    with pytest.raises(ValueError, match="approval_ttl_seconds"):
        MCPHost(CatalogCache(), approval_ttl_seconds=0)


@pytest.mark.asyncio
async def test_arguments_are_snapshotted_before_approval_await(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "approved"}
    pending = await host.invoke(server_id="local", tool_name="read_item", arguments=args, grant=write, transport=transport)
    assert pending.approval_id

    entered = asyncio.Event()
    release = asyncio.Event()

    class BlockingStore:
        def issue(self, ticket: str, digest: str, expires_at: float, *, limit: int) -> bool:
            return True
        def consume(self, ticket: str, digest: str, now: float) -> bool:
            return True

    class BlockingHost(MCPHost):
        async def _consume_approval(self, ticket: str, digest: str) -> bool:
            entered.set()
            await release.wait()
            return True

    blocking_host = BlockingHost(host._catalog, approval_store=BlockingStore())
    task = asyncio.create_task(
        blocking_host.invoke(
            server_id="local", tool_name="read_item", arguments=args,
            grant=write, transport=transport, approval_id=pending.approval_id,
        )
    )
    await entered.wait()
    args["key"] = "changed-after-approval"
    release.set()
    assert await blocking_host.approve(pending.approval_id)
    result = await task

    assert result.decision is Decision.ALLOW
    assert transport.calls == 1
    assert transport.last_arguments == {"key": "approved"}


@pytest.mark.asyncio
async def test_non_json_arguments_are_rejected_before_transport(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    with pytest.raises(ValueError, match="only JSON values"):
        await host.invoke(
            server_id="local", tool_name="read_item",
            arguments={"key": object()}, grant=grant, transport=transport,
        )
    assert transport.calls == 0

@pytest.mark.asyncio
async def test_oversized_arguments_are_rejected_before_transport(setup: tuple[MCPHost, ToolGrant]) -> None:
    catalog_host, grant = setup
    host = MCPHost(catalog_host._catalog, max_argument_bytes=32)
    transport = FakeTransport()
    with pytest.raises(ValueError, match="arguments exceed configured size limit"):
        await host.invoke(
            server_id="local", tool_name="read_item",
            arguments={"key": "x" * 64}, grant=grant, transport=transport,
        )
    assert transport.calls == 0

@pytest.mark.asyncio
async def test_excessively_nested_arguments_fail_closed_before_transport(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    deeply_nested: Any = "leaf"
    for _ in range(2_000):
        deeply_nested = [deeply_nested]
    with pytest.raises(ValueError, match="bounded-depth JSON"):
        await host.invoke(
            server_id="local", tool_name="read_item",
            arguments={"key": deeply_nested}, grant=grant, transport=transport,
        )
    assert transport.calls == 0


def test_argument_size_limit_must_be_positive() -> None:
    with pytest.raises(ValueError, match="max_argument_bytes"):
        MCPHost(CatalogCache(), max_argument_bytes=0)

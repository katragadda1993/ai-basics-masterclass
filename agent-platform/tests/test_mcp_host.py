from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.policy import (
    Decision,
    ToolGrant,
    ToolRequest,
    ToolRisk,
    request_digest,
)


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

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        self.calls += 1
        return self.result


@pytest.fixture
def setup() -> tuple[MCPHost, ToolGrant]:
    catalog = CatalogCache()
    catalog.update("local", [schema()])
    host = MCPHost(catalog)
    grant = ToolGrant("local", "read_item", ToolRisk.READ, allow_read=True)
    return host, grant


@pytest.mark.asyncio
async def test_read_invocation_validates_then_calls(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    result = await host.invoke(
        server_id="local", tool_name="read_item", arguments={"key": "x"},
        grant=grant, transport=transport,
    )
    assert result.decision is Decision.ALLOW
    assert transport.calls == 1


@pytest.mark.asyncio
async def test_missing_grant_denies_without_call(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    transport = FakeTransport()
    result = await host.invoke(
        server_id="local", tool_name="read_item", arguments={"key": "x"},
        grant=None, transport=transport,
    )
    assert result.decision is Decision.DENY
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_invalid_arguments_never_reach_transport(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    with pytest.raises(ValueError, match="Invalid arguments"):
        await host.invoke(
            server_id="local", tool_name="read_item", arguments={"key": 7},
            grant=grant, transport=transport,
        )
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_write_requires_exact_single_use_approval(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "x"}
    request = ToolRequest("local", "read_item", args)
    pending = await host.invoke(
        server_id="local", tool_name="read_item", arguments=args,
        grant=write, transport=transport,
    )
    assert pending.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0
    digest = request_digest(request)
    approved = await host.invoke(
        server_id="local", tool_name="read_item", arguments=args,
        grant=write, transport=transport, approved_digest=digest,
    )
    assert approved.decision is Decision.ALLOW
    replay = await host.invoke(
        server_id="local", tool_name="read_item", arguments=args,
        grant=write, transport=transport, approved_digest=digest,
    )
    assert replay.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 1


@pytest.mark.asyncio
async def test_concurrent_replay_dispatches_at_most_once(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    transport = FakeTransport()
    args = {"key": "race"}
    digest = request_digest(ToolRequest("local", "read_item", args))
    results = await asyncio.gather(*[
        host.invoke(
            server_id="local", tool_name="read_item", arguments=args,
            grant=write, transport=transport, approved_digest=digest,
        )
        for _ in range(8)
    ])
    assert transport.calls == 1
    assert sum(item.decision is Decision.ALLOW for item in results) == 1
    assert sum(item.decision is Decision.REQUIRE_APPROVAL for item in results) == 7


@pytest.mark.asyncio
async def test_approval_for_changed_arguments_is_rejected(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, _ = setup
    write = ToolGrant("local", "read_item", ToolRisk.WRITE, allow_write=True)
    digest = request_digest(ToolRequest("local", "read_item", {"key": "first"}))
    transport = FakeTransport()
    result = await host.invoke(
        server_id="local", tool_name="read_item", arguments={"key": "second"},
        grant=write, transport=transport, approved_digest=digest,
    )
    assert result.decision is Decision.REQUIRE_APPROVAL
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_disabled_grant_denies(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    transport = FakeTransport()
    result = await host.invoke(
        server_id="local", tool_name="read_item", arguments={"key": "x"},
        grant=replace(grant, enabled=False), transport=transport,
    )
    assert result.decision is Decision.DENY
    assert transport.calls == 0


@pytest.mark.asyncio
async def test_malformed_non_json_result_is_rejected(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    with pytest.raises(ValueError, match="non-JSON"):
        await host.invoke(
            server_id="local", tool_name="read_item", arguments={"key": "x"},
            grant=grant, transport=FakeTransport(object()),
        )


@pytest.mark.asyncio
async def test_oversized_text_result_is_rejected(setup: tuple[MCPHost, ToolGrant]) -> None:
    catalog = CatalogCache()
    catalog.update("local", [schema()])
    host = MCPHost(catalog, max_result_bytes=20)
    grant = ToolGrant("local", "read_item", ToolRisk.READ, allow_read=True)
    with pytest.raises(ValueError, match="size limit"):
        await host.invoke(
            server_id="local", tool_name="read_item", arguments={"key": "x"},
            grant=grant, transport=FakeTransport({"long": "x" * 50}),
        )


@pytest.mark.asyncio
async def test_untrusted_text_is_size_bounded(setup: tuple[MCPHost, ToolGrant]) -> None:
    host, grant = setup
    with pytest.raises(ValueError, match="size limit"):
        await host.invoke(
            server_id="local", tool_name="read_item", arguments={"key": "x"},
            grant=grant, transport=FakeTransport(
                {"content": [{"type": "text", "text": "z" * 20_001}]}
            ),
        )

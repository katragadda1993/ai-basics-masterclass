"""Aggregate MCP discovery limits prevent page-count-only memory exhaustion."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig


class PagedClient:
    def __init__(self, pages: dict[str | None, tuple[list[object], str | None]]) -> None:
        self.pages = pages

    async def list_tools(self, *, cursor: str | None = None) -> object:
        items, next_cursor = self.pages[cursor]
        return SimpleNamespace(tools=items, next_cursor=next_cursor)


def make_connection(client: PagedClient, *, max_items: int) -> MCPConnection:
    connection = MCPConnection(
        MCPServerConfig(
            server_id="test",
            transport="streamable_http",
            endpoint="http://127.0.0.1:8000/mcp",
        ),
        max_items=max_items,
    )
    connection._client = client  # type: ignore[assignment]
    return connection


@pytest.mark.asyncio
async def test_listing_rejects_aggregate_items_over_limit() -> None:
    client = PagedClient({
        None: ([object(), object()], "next"),
        "next": ([object()], None),
    })
    connection = make_connection(client, max_items=2)
    with pytest.raises(RuntimeError, match="3 item limit|2 item limit"):
        await connection.list_tools()


@pytest.mark.asyncio
async def test_listing_accepts_items_at_limit_across_pages() -> None:
    first, second = object(), object()
    client = PagedClient({
        None: ([first], "next"),
        "next": ([second], None),
    })
    connection = make_connection(client, max_items=2)
    assert await connection._list_all("list_tools") == [first, second]


def test_listing_item_limit_must_be_bounded() -> None:
    config = MCPServerConfig(
        server_id="test",
        transport="streamable_http",
        endpoint="http://127.0.0.1:8000/mcp",
    )
    with pytest.raises(ValueError, match="max_items"):
        MCPConnection(config, max_items=0)
    with pytest.raises(ValueError, match="max_items"):
        MCPConnection(config, max_items=100_001)


@pytest.mark.asyncio
async def test_paginated_listing_uses_one_end_to_end_deadline() -> None:
    import asyncio

    class SlowPagedClient:
        async def list_tools(self, *, cursor: str | None = None) -> object:
            await asyncio.sleep(0.6)
            return SimpleNamespace(tools=[object()], next_cursor="next" if cursor is None else None)

    connection = make_connection(SlowPagedClient(), max_items=10)
    connection.timeout_seconds = 1
    with pytest.raises(TimeoutError):
        await connection.list_tools()

from __future__ import annotations

import json

import httpx
import pytest

from agent_platform.mcp.stateless_http import (
    StatelessHTTPConfig,
    StatelessMCPHTTPConnection,
)


def _config() -> StatelessHTTPConfig:
    return StatelessHTTPConfig(
        server_id="catalog-fixture",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )


def _tool(name: str) -> dict:
    return {
        "name": name,
        "description": "A fixture tool",
        "inputSchema": {"type": "object", "properties": {}},
    }


def _response(request_id: int, tools: list[dict], cursor: str | None = None) -> dict:
    result = {
        "resultType": "complete",
        "ttlMs": 1000,
        "cacheScope": "private",
        "tools": tools,
    }
    if cursor is not None:
        result["nextCursor"] = cursor
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


@pytest.mark.asyncio
async def test_duplicate_tool_names_across_pages_fail_closed():
    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        cursor = body["params"].get("cursor")
        result = (
            _response(body["id"], [_tool("inspect")], "page-2")
            if cursor is None
            else _response(body["id"], [_tool("inspect")])
        )
        return httpx.Response(200, json=result)

    connection = StatelessMCPHTTPConnection(_config(), transport=httpx.MockTransport(handler))
    async with connection:
        with pytest.raises(ValueError, match="duplicate tool name"):
            await connection.list_tools()


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_name", ["", "   ", None, 42])
async def test_missing_or_invalid_tool_name_fails_closed(bad_name):
    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        return httpx.Response(200, json=_response(body["id"], [_tool(bad_name)]))

    connection = StatelessMCPHTTPConnection(_config(), transport=httpx.MockTransport(handler))
    async with connection:
        with pytest.raises(ValueError, match="tool name"):
            await connection.list_tools()


@pytest.mark.asyncio
async def test_duplicate_tool_name_is_rejected_before_catalog_return():
    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        return httpx.Response(
            200, json=_response(body["id"], [_tool("inspect"), _tool("inspect")])
        )

    connection = StatelessMCPHTTPConnection(_config(), transport=httpx.MockTransport(handler))
    async with connection:
        with pytest.raises(ValueError, match="duplicate tool name"):
            await connection.list_tools()

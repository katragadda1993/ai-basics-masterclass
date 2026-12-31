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
        server_id="fixture",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("result", "exception", "message"),
    [
        ({"resultType": "complete", "tools": []}, None, None),
        (
            {"resultType": "input_required", "inputRequests": {"confirm": {}}},
            NotImplementedError,
            "multi-round-trip",
        ),
        ({"tools": []}, ValueError, "resultType"),
        ({"resultType": "unknown"}, ValueError, "resultType"),
    ],
)
async def test_request_never_treats_interim_or_untyped_result_as_complete(
    result, exception, message
):
    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={
                "jsonrpc": "2.0",
                "id": body["id"],
                "result": result,
            },
        )

    connection = StatelessMCPHTTPConnection(
        _config(), transport=httpx.MockTransport(handler)
    )
    async with connection:
        if exception is None:
            response = await connection.request("tools/list")
            assert response == result
        else:
            with pytest.raises(exception, match=message):
                await connection.request("tools/list")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw",
    [
        b'{"jsonrpc":"2.0","jsonrpc":"1.0","id":1,"result":{"resultType":"complete"}}',
        b'{"jsonrpc":"2.0","id":1,"result":{"resultType":"complete","resultType":"input_required"}}',
    ],
)
async def test_stateless_http_rejects_duplicate_json_object_keys(raw):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"content-type": "application/json"}, content=raw
        )

    connection = StatelessMCPHTTPConnection(
        _config(), transport=httpx.MockTransport(handler)
    )
    async with connection:
        with pytest.raises(ValueError, match="duplicate key"):
            await connection.request("tools/list")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw",
    [
        b'data: {"jsonrpc":"2.0","jsonrpc":"1.0","id":1,"result":{"resultType":"complete"}}\\n\\n',
        b'data: {"jsonrpc":"2.0","id":1,"result":{"resultType":"complete","resultType":"input_required"}}\\n\\n',
    ],
)
async def test_stateless_sse_rejects_duplicate_json_object_keys(raw):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=raw,
        )

    connection = StatelessMCPHTTPConnection(
        _config(), transport=httpx.MockTransport(handler)
    )
    async with connection:
        with pytest.raises(ValueError, match="duplicate key"):
            await connection.request("tools/list")

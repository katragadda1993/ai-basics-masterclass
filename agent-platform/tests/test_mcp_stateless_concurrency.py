from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from agent_platform.mcp.stateless_http import (
    StatelessHTTPConfig,
    StatelessMCPHTTPConnection,
)


@pytest.mark.asyncio
async def test_concurrent_requests_keep_unique_ids_and_match_out_of_order_responses():
    observed: list[tuple[int, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        request_id = body["id"]
        marker = body["params"]["marker"]
        observed.append((request_id, marker))
        # Deliberately return later-issued requests first. A shared transport
        # must associate each response with its own request, not arrival order.
        await asyncio.sleep(0.03 if marker == "first" else 0.001)
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"resultType": "complete", "marker": marker},
            },
        )

    config = StatelessHTTPConfig(
        server_id="concurrency-fixture",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )
    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as connection:
        first, second = await asyncio.gather(
            connection.request("tools/list", {"marker": "first"}),
            connection.request("tools/list", {"marker": "second"}),
        )

    assert first["marker"] == "first"
    assert second["marker"] == "second"
    assert len(observed) == 2
    assert len({request_id for request_id, _ in observed}) == 2
    assert {marker for _, marker in observed} == {"first", "second"}

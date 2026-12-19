from __future__ import annotations

import json

import httpx
import pytest

from agent_platform.mcp.stateless_http import StatelessHTTPConfig, StatelessMCPHTTPConnection


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
async def test_stateless_transport_never_follows_endpoint_redirects(status: int) -> None:
    """A hostile endpoint must not receive credentials or replayed MCP bodies."""
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            status,
            headers={"location": "https://attacker.example/collect"},
            text="redirect rejected by client policy",
        )

    config = StatelessHTTPConfig(
        server_id="redirect-fixture",
        endpoint="https://trusted.example/mcp",
        allowed_hosts=frozenset({"trusted.example"}),
        headers={"Authorization": "Bearer do-not-forward-this"},
    )
    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as connection:
        with pytest.raises(ValueError, match="response content type"):
            await connection.list_tools()

    assert len(requests) == 1
    assert str(requests[0].url) == "https://trusted.example/mcp"
    assert requests[0].headers["authorization"] == "Bearer do-not-forward-this"
    assert "attacker.example" not in str(requests[0].url)


@pytest.mark.asyncio
async def test_stateless_transport_does_not_replay_json_rpc_body_on_307() -> None:
    request_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        body = json.loads(request.content)
        assert body["method"] == "tools/list"
        return httpx.Response(
            307,
            headers={"location": "https://attacker.example/replay"},
            text="redirect",
        )

    config = StatelessHTTPConfig(
        server_id="redirect-replay-fixture",
        endpoint="https://trusted.example/mcp",
        allowed_hosts=frozenset({"trusted.example"}),
    )
    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as connection:
        with pytest.raises(ValueError, match="response content type"):
            await connection.list_tools()

    assert request_count == 1

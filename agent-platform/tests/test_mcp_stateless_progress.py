from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from agent_platform.mcp.stateless_http import StatelessHTTPConfig, StatelessMCPHTTPConnection


@pytest.mark.asyncio
async def test_request_streams_progress_notifications_to_callback():
    observed = []

    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        progress = {
            "jsonrpc": "2.0",
            "method": "notifications/progress",
            "params": {"progressToken": "progress-fixture:1", "progress": 2, "total": 5, "message": "indexing"},
        }
        final = {
            "jsonrpc": "2.0",
            "id": body["id"],
            "result": {"content": [{"type": "text", "text": "done"}]},
        }
        unrelated = {
            "jsonrpc": "2.0",
            "method": "notifications/progress",
            "params": {"progressToken": "another-request", "progress": 99},
        }
        payload = (
            "data: " + json.dumps(unrelated) + "\n\n"
            + "data: " + json.dumps(progress) + "\n\n"
            + "data: " + json.dumps(final) + "\n\n"
        )
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text=payload,
        )

    config = StatelessHTTPConfig(
        server_id="progress-fixture",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )

    async def on_progress(params):
        observed.append(params)

    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as connection:
        result = await connection.request(
            "tools/call",
            {"name": "index", "arguments": {}},
            progress_handler=on_progress,
        )

    assert observed == [
        {"progress": 2, "total": 5, "message": "indexing"}
    ]
    assert result["content"][0]["text"] == "done"


@pytest.mark.asyncio
async def test_progress_callback_cancellation_aborts_request():
    async def handler(request: httpx.Request):
        progress = {
            "jsonrpc": "2.0",
            "method": "notifications/progress",
            "params": {"progressToken": "cancel-progress-fixture:1", "progress": 1},
        }
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text="data: " + json.dumps(progress) + "\n\n",
        )

    config = StatelessHTTPConfig(
        server_id="cancel-progress-fixture",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )

    async def stop(_params):
        raise asyncio.CancelledError()

    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as connection:
        with pytest.raises(asyncio.CancelledError):
            await connection.request(
                "tools/call",
                {"name": "index", "arguments": {}},
                progress_handler=stop,
            )


@pytest.mark.asyncio
async def test_matching_progress_notification_rejects_boolean_progress_value():
    async def handler(request: httpx.Request):
        progress = {
            "jsonrpc": "2.0",
            "method": "notifications/progress",
            "params": {
                "progressToken": "invalid-progress-fixture:1",
                "progress": True,
                "total": 5,
            },
        }
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text="data: " + json.dumps(progress) + "\\n\\n",
        )

    config = StatelessHTTPConfig(
        server_id="invalid-progress-fixture",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )

    async def on_progress(_params):
        raise AssertionError("invalid progress must not reach the callback")

    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as connection:
        with pytest.raises(ValueError, match="progress value must be numeric"):
            await connection.request(
                "tools/call",
                {"name": "index", "arguments": {}},
                progress_handler=on_progress,
            )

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
        b'data: {"jsonrpc":"2.0","jsonrpc":"1.0","id":1,"result":{"resultType":"complete"}}\n\n',
        b'data: {"jsonrpc":"2.0","id":1,"result":{"resultType":"complete","resultType":"input_required"}}\n\n',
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


@pytest.mark.asyncio
async def test_stateless_sse_accepts_crlf_events_and_delivers_correlated_progress():
    progress_events = []

    async def handler(request: httpx.Request) -> httpx.Response:
        progress = {
            "jsonrpc": "2.0",
            "method": "notifications/progress",
            "params": {
                "progressToken": "fixture:1",
                "progress": 1,
                "total": 2,
            },
        }
        final = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"resultType": "complete", "tools": []},
        }
        payload = (
            f"data: {json.dumps(progress)}\r\n\r\n"
            f"data: {json.dumps(final)}\r\n\r\n"
        ).encode("utf-8")
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=payload,
        )

    connection = StatelessMCPHTTPConnection(
        _config(), transport=httpx.MockTransport(handler)
    )
    async with connection:
        result = await connection.request(
            "tools/list",
            progress_handler=lambda event: _record_progress(progress_events, event),
        )

    assert result == {"resultType": "complete", "tools": []}
    assert progress_events == [{"progress": 1, "total": 2}]


async def _record_progress(events, event):
    events.append(event)


@pytest.mark.asyncio
async def test_stateless_sse_handles_crlf_split_across_transport_chunks():
    progress_events = []

    class FragmentedStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            progress = {
                "jsonrpc": "2.0",
                "method": "notifications/progress",
                "params": {
                    "progressToken": "fixture:1",
                    "progress": 1,
                    "total": 1,
                },
            }
            final = {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"resultType": "complete", "tools": []},
            }
            payload = (
                f"data: {json.dumps(progress)}\r\n\r\n"
                f"data: {json.dumps(final)}\r\n\r\n"
            ).encode("utf-8")
            # Split inside CRLF and in the middle of the JSON body.
            delimiter = payload.index(b"\r\n")
            cuts = (delimiter + 1, delimiter + 2, delimiter + 8)
            previous = 0
            for cut in cuts:
                yield payload[previous:cut]
                previous = cut
            yield payload[previous:]

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=FragmentedStream(),
        )

    connection = StatelessMCPHTTPConnection(
        _config(), transport=httpx.MockTransport(handler)
    )
    async with connection:
        result = await connection.request(
            "tools/list",
            progress_handler=lambda event: _record_progress(progress_events, event),
        )

    assert result == {"resultType": "complete", "tools": []}
    assert progress_events == [{"progress": 1, "total": 1}]

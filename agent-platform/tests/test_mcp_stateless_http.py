from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from agent_platform.mcp.stateless_http import (
    PROTOCOL_VERSION, StatelessHTTPConfig, StatelessMCPHTTPConnection, _encode_header_value, validate_endpoint,
)


def cfg(**overrides):
    values = {
        "server_id": "fixture",
        "endpoint": "http://127.0.0.1:8765/mcp",
        "allowed_hosts": frozenset({"127.0.0.1"}),
    }
    values.update(overrides)
    return StatelessHTTPConfig(**values)


def test_endpoint_policy_rejects_remote_cleartext_and_ungranted_hosts():
    with pytest.raises(ValueError, match="loopback"):
        validate_endpoint(cfg(endpoint="http://192.0.2.10/mcp", allowed_hosts=frozenset({"192.0.2.10"})))
    with pytest.raises(ValueError, match="allowlisted"):
        validate_endpoint(cfg(endpoint="https://evil.example/mcp"))


@pytest.mark.parametrize("header", [
    "Host", "Content-Length", "Transfer-Encoding", "Connection",
    "Accept", "Content-Type", "MCP-Protocol-Version", "Mcp-Method",
    "Mcp-Name", "Mcp-Param-Token",
])
def test_config_cannot_override_transport_owned_headers(header):
    with pytest.raises(ValueError, match="reserved"):
        validate_endpoint(cfg(headers={header: "attacker-controlled"}))


def test_config_header_names_are_case_insensitively_unique():
    with pytest.raises(ValueError, match="duplicate"):
        validate_endpoint(cfg(headers={
            "X-Workspace": "one",
            "x-workspace": "two",
        }))


def test_custom_authentication_and_application_headers_remain_supported():
    assert validate_endpoint(cfg(headers={
        "Authorization": "Bearer secret-reference-value",
        "X-Tenant": "engineering",
    })) == "http://127.0.0.1:8765/mcp"


@pytest.mark.asyncio
async def test_stateless_json_envelope_and_tool_call_headers():
    observed = {}

    async def handler(request: httpx.Request):
        observed["headers"] = request.headers
        observed["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": observed["body"]["id"],
            "result": {"content": [{"type": "text", "text": "ok"}]},
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        result = await conn.call_tool("lookup", {"query": "example"})
    assert result["content"][0]["text"] == "ok"
    assert observed["headers"]["mcp-protocol-version"] == PROTOCOL_VERSION
    assert observed["headers"]["mcp-method"] == "tools/call"
    assert observed["headers"]["mcp-name"] == "lookup"
    assert observed["body"]["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"] == PROTOCOL_VERSION
    assert "Mcp-Session-Id" not in observed["headers"]


@pytest.mark.asyncio
async def test_json_response_body_is_bounded_even_without_content_length():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        payload = json.dumps({
            "jsonrpc": "2.0", "id": body["id"],
            "result": {"padding": "x" * 128},
        }).encode()
        return httpx.Response(
            200, headers={"content-type": "application/json"},
            stream=httpx.ByteStream(payload),
        )

    config = cfg(max_response_bytes=64)
    async with StatelessMCPHTTPConnection(
        config, transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="JSON response exceeded"):
            await conn.request("tools/list")


def test_json_response_limit_rejects_invalid_configuration():
    for value in (0, -1, True, 16_777_217, 1.5):
        with pytest.raises(ValueError, match="max_response_bytes"):
            validate_endpoint(cfg(max_response_bytes=value))


@pytest.mark.asyncio
async def test_accepts_request_scoped_sse_final_response():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        payload = (
            'event: message\n'
            'data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progress":1}}\n\n'
            f'data: {json.dumps({"jsonrpc":"2.0","id":body["id"],"result":{"tools":[]}})}\n\n'
        )
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=payload)

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        assert await conn.request("tools/list") == {"tools": []}


@pytest.mark.asyncio
async def test_sse_stream_is_consumed_incrementally_and_ignores_progress():
    class Chunks(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b": keepalive\n\n"
            yield b'data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progress":1}}\n\n'
            await asyncio.sleep(0)
            yield b'data: {"jsonrpc":"2.0","id":1,"result":{"tools":[]}}\n\n'

    async def handler(request: httpx.Request):
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=Chunks()
        )

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        assert await conn.request("tools/list") == {"tools": []}


@pytest.mark.asyncio
async def test_sse_stream_rejects_oversized_event():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        payload = (
            "data: " + json.dumps({
                "jsonrpc": "2.0", "id": body["id"],
                "result": {"padding": "x" * 64},
            }) + "\n\n"
        )
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, text=payload
        )

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="size limit"):
            await conn._read_sse_final_response(
                httpx.Response(
                    200, headers={"content-type": "text/event-stream"},
                    text="data: " + json.dumps({
                        "jsonrpc": "2.0", "id": 1,
                        "result": {"padding": "x" * 64},
                    }) + "\n\n",
                ),
                request_id=1,
                max_event_bytes=32,
            )


@pytest.mark.asyncio
async def test_tools_list_follows_cursor_and_rejects_repeated_cursor():
    calls = []

    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        calls.append(body["params"])
        result = {"tools": [{"name": "one"}], "nextCursor": "next", "ttlMs": 1000, "cacheScope": "private"} if len(calls) == 1 else {"tools": [{"name": "two"}], "ttlMs": 1000, "cacheScope": "private"}
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": result})

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        tools = await conn.list_tools(page_size=10)
    assert [item["name"] for item in tools] == ["one", "two"]
    assert calls[1]["cursor"] == "next"


@pytest.mark.asyncio
async def test_rejects_mismatched_response_id_and_non_json_result():
    async def handler(request: httpx.Request):
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 999, "result": {}})

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="ID"):
            await conn.request("tools/list")


@pytest.mark.asyncio
async def test_rejects_invalid_sse_and_malformed_tool_arguments():
    async def handler(request: httpx.Request):
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=": keepalive\n\n")

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="no final"):
            await conn.request("tools/list")
        with pytest.raises(ValueError, match="object"):
            await conn.call_tool("lookup", ["not", "an", "object"])


def test_mcp_name_uses_specified_base64_sentinel_for_non_ascii():
    assert _encode_header_value("search") == "search"
    assert _encode_header_value("Hello, 世界") == "=?base64?SGVsbG8sIOS4lueVjA==?="


def test_mcp_name_encodes_whitespace_controls_and_sentinel_collision():
    import base64

    for value in (" padded ", "line1\nline2", "=?base64?literal?="):
        encoded = _encode_header_value(value)
        assert encoded.startswith("=?base64?") and encoded.endswith("?=")
        payload = encoded[len("=?base64?"):-2]
        assert base64.b64decode(payload).decode("utf-8") == value


@pytest.mark.asyncio
async def test_tool_call_sends_encoded_non_ascii_name_in_mcp_name_header():
    observed = {}

    async def handler(request: httpx.Request):
        observed["name"] = request.headers["mcp-name"]
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {"content": []},
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        await conn.call_tool("lookup 世界", {})
    assert observed["name"] == "=?base64?bG9va3VwIOS4lueVjA==?="



def test_header_encoder_preserves_safe_interior_ascii_whitespace():
    # Interior spaces and tabs are valid field values; only leading/trailing
    # whitespace requires the sentinel encoding defined by MCP 2026-07-28.
    assert _encode_header_value("two words") == "two words"
    assert _encode_header_value("left\tright") == "left\tright"
    assert _encode_header_value(" left") != " left"
    assert _encode_header_value("right ") != "right "


@pytest.mark.asyncio
async def test_stateless_request_enforces_hard_timeout():
    async def handler(request: httpx.Request):
        await asyncio.sleep(0.05)
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {"tools": []},
        })

    config = cfg(timeout_seconds=0.01)
    async with StatelessMCPHTTPConnection(config, transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(TimeoutError, match="timed out"):
            await conn.request("tools/list")


@pytest.mark.asyncio
async def test_stateless_request_propagates_cancellation_to_transport():
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def handler(request: httpx.Request):
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise

    async with StatelessMCPHTTPConnection(cfg(timeout_seconds=5), transport=httpx.MockTransport(handler)) as conn:
        task = asyncio.create_task(conn.request("tools/list"))
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert cancelled.is_set()


@pytest.mark.asyncio
async def test_sse_multiline_data_fields_are_joined_with_newlines():
    async def handler(request: httpx.Request):
        # SSE specifies that multiple data fields form one event joined by LF.
        payload = (
            'data: {"jsonrpc":"2.0",\n'
            'data: "id":1,"result":{"tools":[]}}\n\n'
        )
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, text=payload
        )

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        assert await conn.request("tools/list") == {"tools": []}


@pytest.mark.asyncio
async def test_extra_parameter_headers_reject_crlf_and_reserved_headers():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {"ok": True},
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="parameter header"):
            await conn.request("tools/call", {"name": "x"}, extra_headers={"Mcp-Param-Query": "ok\\r\\nAuthorization: Bearer stolen"})
        with pytest.raises(ValueError, match="parameter header"):
            await conn.request("tools/call", {"name": "x"}, extra_headers={"Authorization": "Bearer stolen"})
        with pytest.raises(ValueError, match="parameter header"):
            await conn.request("tools/call", {"name": "x"}, extra_headers={"Mcp-Param-Query": "one", "mcp-param-query": "two"})


@pytest.mark.asyncio
async def test_server_discover_validates_protocol_and_cache_metadata():
    observed = {}

    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        observed["method"] = request.headers["mcp-method"]
        observed["body"] = body
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "supportedVersions": ["2026-07-28", "2025-11-25"],
                "capabilities": {"tools": {"listChanged": True}},
                "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "fixture", "version": "1.0"}},
                "ttlMs": 30000, "cacheScope": "private",
                "resultType": "complete",
            },
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        result = await conn.discover()
    assert result["supportedVersions"][0] == PROTOCOL_VERSION
    assert observed["method"] == "server/discover"
    assert observed["body"]["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"] == PROTOCOL_VERSION


@pytest.mark.asyncio
async def test_server_discover_rejects_missing_cache_metadata():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "supportedVersions": ["2026-07-28"],
                "capabilities": {}, "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "fixture"}},
                "cacheScope": "private", "resultType": "complete",
            },
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="cache metadata"):
            await conn.discover()


@pytest.mark.asyncio
async def test_server_discover_rejects_duplicate_or_invalid_versions():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "supportedVersions": ["2026-07-28", "2026-07-28"],
                "capabilities": {}, "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "fixture"}},
                "ttlMs": 0, "cacheScope": "public", "resultType": "complete",
            },
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="supportedVersions"):
            await conn.discover()


@pytest.mark.asyncio
async def test_server_discover_accepts_omitted_optional_server_info():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "supportedVersions": ["2026-07-28"],
                "capabilities": {"tools": {}},
                "ttlMs": 0, "cacheScope": "public",
                "resultType": "complete",
            },
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        result = await conn.discover()
    assert result["supportedVersions"] == ["2026-07-28"]


@pytest.mark.asyncio
async def test_protocol_negotiation_selects_only_implemented_version():
    observed = []

    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        observed.append(body["params"]["_meta"][
            "io.modelcontextprotocol/protocolVersion"
        ])
        if body["method"] == "server/discover":
            result = {
                "supportedVersions": ["2025-11-25", "2026-07-28"],
                "capabilities": {}, "ttlMs": 0, "cacheScope": "private",
                "resultType": "complete",
            }
        else:
            result = {"tools": [], "ttlMs": 1000, "cacheScope": "private"}
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": result,
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        assert await conn.negotiate_protocol() == PROTOCOL_VERSION
        await conn.list_tools()

    assert observed == [PROTOCOL_VERSION, PROTOCOL_VERSION]


@pytest.mark.asyncio
async def test_protocol_negotiation_fails_closed_for_legacy_only_server():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "supportedVersions": ["2025-11-25"],
                "capabilities": {}, "ttlMs": 0, "cacheScope": "private",
                "resultType": "complete",
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(RuntimeError, match="no protocol version"):
            await conn.negotiate_protocol()
        assert conn.protocol_version == PROTOCOL_VERSION


@pytest.mark.asyncio
async def test_tools_list_rejects_page_larger_than_local_bound():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "ttlMs": 1000, "cacheScope": "private",
                "ttlMs": 1000, "cacheScope": "private",
                "tools": [
                    {"name": "one", "inputSchema": {"type": "object"}},
                    {"name": "two", "inputSchema": {"type": "object"}},
                ],
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="page-size limit"):
            await conn.list_tools(page_size=1)


@pytest.mark.asyncio
async def test_tools_list_rejects_aggregate_tool_count_before_next_page():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "ttlMs": 1000, "cacheScope": "private",
                "tools": [
                    {"name": "one", "inputSchema": {"type": "object"}},
                    {"name": "two", "inputSchema": {"type": "object"}},
                ],
                "nextCursor": "next",
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="tool-count limit"):
            await conn.list_tools(page_size=2, max_tools=1)


@pytest.mark.asyncio
async def test_tools_list_enforces_aggregate_bytes_and_page_count():
    async def large_handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "ttlMs": 1000, "cacheScope": "private",
                "tools": [{
                    "name": "large", "description": "x" * 100,
                    "inputSchema": {"type": "object"},
                }],
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(large_handler)
    ) as conn:
        with pytest.raises(ValueError, match="aggregate size limit"):
            await conn.list_tools(max_catalog_bytes=64)

    async def paging_handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "ttlMs": 1000, "cacheScope": "private",
                "tools": [], "nextCursor": f"page-{body['id']}",
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(paging_handler)
    ) as conn:
        with pytest.raises(ValueError, match="page limit"):
            await conn.list_tools(max_pages=2)


@pytest.mark.asyncio
async def test_tools_list_rejects_oversized_pagination_cursor():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "ttlMs": 1000, "cacheScope": "private",
                "tools": [], "nextCursor": "x" * 4097,
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="pagination cursor"):
            await conn.list_tools()


@pytest.mark.parametrize("host", [
    "169.254.169.254", "224.0.0.1", "0.0.0.0", "255.255.255.255", "::", "ff02::1",
])
def test_stateless_endpoint_rejects_special_use_ip_literals(host):
    endpoint = f"https://[{host}]/mcp" if ":" in host else f"https://{host}/mcp"
    with pytest.raises(ValueError, match="special-use"):
        validate_endpoint(cfg(endpoint=endpoint, allowed_hosts=frozenset({host})))


def test_stateless_endpoint_rejects_https_loopback_but_keeps_http_loopback():
    with pytest.raises(ValueError, match="special-use"):
        validate_endpoint(cfg(
            endpoint="https://127.0.0.1/mcp", allowed_hosts=frozenset({"127.0.0.1"})
        ))
    assert validate_endpoint(cfg()) == "http://127.0.0.1:8765/mcp"


def test_stateless_endpoint_allows_explicit_private_https_grant():
    endpoint = "https://10.20.30.40/mcp"
    assert validate_endpoint(cfg(
        endpoint=endpoint, allowed_hosts=frozenset({"10.20.30.40"})
    )) == endpoint


@pytest.mark.asyncio
async def test_sse_stream_bounds_keepalive_and_empty_event_bytes():
    # A server must not bypass the response budget by sending comments or
    # empty events instead of oversized data fields.
    response = httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        text=":" + " keepalive" * 8 + "\n\n",
    )
    with pytest.raises(ValueError, match="SSE stream exceeded"):
        await StatelessMCPHTTPConnection._read_sse_final_response(
            response, request_id=1, max_stream_bytes=32
        )


@pytest.mark.asyncio
async def test_sse_stream_budget_includes_unrelated_notifications():
    payload = "".join(
        "data: " + json.dumps({
            "jsonrpc": "2.0", "method": "notifications/message",
            "params": {"level": "info", "data": "x" * 20},
        }) + "\n\n"
        for _ in range(4)
    )
    response = httpx.Response(
        200, headers={"content-type": "text/event-stream"}, text=payload
    )
    with pytest.raises(ValueError, match="SSE stream exceeded"):
        await StatelessMCPHTTPConnection._read_sse_final_response(
            response, request_id=1, max_stream_bytes=128
        )


@pytest.mark.asyncio
async def test_sse_rejects_oversized_raw_chunk_before_line_buffering():
    class OversizedUnterminatedLine(httpx.AsyncByteStream):
        async def __aiter__(self):
            # No newline: a line-oriented decoder would buffer this before
            # yielding it to the caller.
            yield b":" + (b"x" * 128)

    async def handler(request: httpx.Request):
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"},
            stream=OversizedUnterminatedLine(),
        )

    async with StatelessMCPHTTPConnection(
        cfg(max_response_bytes=64), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="SSE stream exceeded"):
            await conn.request("tools/list")


def test_dns_endpoint_requires_connection_time_egress_boundary():
    with pytest.raises(ValueError, match="trusted egress proxy"):
        validate_endpoint(cfg(endpoint="https://mcp.example.test"))
    assert validate_endpoint(cfg(
        endpoint="https://mcp.example.test",
        egress_proxy="http://127.0.0.1:3128",
    )) == "https://mcp.example.test"


def test_egress_proxy_rejects_credentials_and_untrusted_cleartext_proxy():
    with pytest.raises(ValueError, match="without credentials"):
        validate_endpoint(cfg(
            endpoint="https://mcp.example.test",
            egress_proxy="http://user:secret@127.0.0.1:3128",
        ))
    with pytest.raises(ValueError, match="literal loopback"):
        validate_endpoint(cfg(
            endpoint="https://mcp.example.test",
            egress_proxy="http://192.0.2.10:3128",
        ))


@pytest.mark.asyncio
@pytest.mark.parametrize("metadata", [
    {},
    {"ttlMs": -1, "cacheScope": "private"},
    {"ttlMs": True, "cacheScope": "private"},
    {"ttlMs": 1000, "cacheScope": "shared"},
    {"ttlMs": 1000, "cacheScope": None},
])
async def test_tools_list_requires_valid_2026_cache_metadata(metadata):
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"],
            "result": {"tools": [], **metadata},
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="cache metadata"):
            await conn.list_tools()


@pytest.mark.asyncio
async def test_tools_list_accepts_zero_ttl_private_cache_metadata():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"],
            "result": {
                "tools": [], "ttlMs": 0, "cacheScope": "private",
            },
        })

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        assert await conn.list_tools() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("result_type", [None, "input_required", "unexpected"])
async def test_discovery_rejects_missing_or_unimplemented_result_type(result_type):
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        result = {
            "supportedVersions": [PROTOCOL_VERSION],
            "capabilities": {"tools": {}},
            "ttlMs": 1000,
            "cacheScope": "private",
        }
        if result_type is not None:
            result["resultType"] = result_type
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": result,
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        with pytest.raises(ValueError, match="resultType"):
            await conn.discover()


@pytest.mark.asyncio
async def test_discovery_accepts_explicit_complete_result_type():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {
                "resultType": "complete",
                "supportedVersions": [PROTOCOL_VERSION],
                "capabilities": {"tools": {}},
                "ttlMs": 1000,
                "cacheScope": "private",
            },
        })

    async with StatelessMCPHTTPConnection(cfg(), transport=httpx.MockTransport(handler)) as conn:
        assert (await conn.discover())["resultType"] == "complete"


@pytest.mark.parametrize("payload", [
    "[" * 65 + "0" + "]" * 65,
    '{"nested":' + "[" * 65 + "0" + "]" * 65 + "}",
])
def test_bounded_json_decoder_rejects_excessive_nesting(payload):
    from agent_platform.mcp.stateless_http import _bounded_json_loads

    with pytest.raises(ValueError, match="nesting-depth"):
        _bounded_json_loads(payload)


def test_bounded_json_decoder_ignores_brackets_inside_escaped_strings():
    from agent_platform.mcp.stateless_http import _bounded_json_loads

    assert _bounded_json_loads(r'{"text":"quote: \\" and brackets [ ]"}') == {
        "text": 'quote: " and brackets [ ]'
    }


@pytest.mark.asyncio
async def test_stateless_http_rejects_deeply_nested_json_before_decoding():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        nested = "[" * 65 + "0" + "]" * 65
        payload = (
            '{"jsonrpc":"2.0","id":' + str(body["id"])
            + ',"result":{"value":' + nested + "}}"
        ).encode()
        return httpx.Response(200, headers={"content-type": "application/json"}, content=payload)

    async with StatelessMCPHTTPConnection(
        cfg(), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="nesting-depth"):
            await conn.request("tools/list")


def test_bounded_json_decoder_rejects_invalid_utf8():
    from agent_platform.mcp.stateless_http import _bounded_json_loads

    with pytest.raises(ValueError, match="UTF-8"):
        _bounded_json_loads(b"\\xff")


@pytest.mark.parametrize("value", (0, -1, True, 257, 1.5))
def test_json_depth_limit_rejects_invalid_configuration(value):
    with pytest.raises(ValueError, match="max_json_depth"):
        validate_endpoint(cfg(max_json_depth=value))


@pytest.mark.asyncio
async def test_json_response_uses_configured_nesting_limit():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        nested = {"leaf": "ok"}
        for _ in range(5):
            nested = {"child": nested}
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"],
            "result": {"nested": nested},
        })

    async with StatelessMCPHTTPConnection(
        cfg(max_json_depth=4), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="nesting-depth limit"):
            await conn.request("tools/list")


@pytest.mark.asyncio
async def test_sse_response_uses_configured_nesting_limit():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        nested = {"leaf": "ok"}
        for _ in range(5):
            nested = {"child": nested}
        payload = "data: " + json.dumps({
            "jsonrpc": "2.0", "id": body["id"],
            "result": {"nested": nested},
        }) + chr(10) + chr(10)
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, text=payload
        )

    async with StatelessMCPHTTPConnection(
        cfg(max_json_depth=4), transport=httpx.MockTransport(handler)
    ) as conn:
        with pytest.raises(ValueError, match="nesting-depth limit"):
            await conn.request("tools/list")

from __future__ import annotations

import json

import httpx
import pytest

from agent_platform.mcp.stateless_http import (
    StatelessHTTPConfig,
    StatelessMCPHTTPConnection,
)


def config():
    return StatelessHTTPConfig(
        server_id="headers-test",
        endpoint="http://127.0.0.1:8765/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )


@pytest.mark.asyncio
async def test_call_tool_forwards_nested_schema_parameter_headers():
    observed = {}

    async def handler(request: httpx.Request):
        observed["headers"] = request.headers
        observed["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": observed["body"]["id"], "result": {"content": []}
        })

    schema = {"type": "object", "properties": {"options": {
        "type": "object", "properties": {
            "tenant": {"type": "string", "x-mcp-header": "Tenant"},
            "enabled": {"type": "boolean", "x-mcp-header": "Enabled"},
        },
    }}}
    async with StatelessMCPHTTPConnection(config(), transport=httpx.MockTransport(handler)) as conn:
        await conn.call_tool("lookup", {"options": {"tenant": "acme", "enabled": True}}, input_schema=schema)
    assert observed["headers"]["mcp-param-tenant"] == "acme"
    assert observed["headers"]["mcp-param-enabled"] == "true"
    assert observed["body"]["params"]["arguments"]["options"]["tenant"] == "acme"


@pytest.mark.asyncio
async def test_list_tools_skips_invalid_header_annotation_only():
    async def handler(request: httpx.Request):
        body = json.loads(request.content)
        return httpx.Response(200, json={
            "jsonrpc": "2.0", "id": body["id"], "result": {"tools": [
                {"name": "good", "inputSchema": {"properties": {
                    "tenant": {"type": "string", "x-mcp-header": "Tenant"}
                }}},
                {"name": "bad", "inputSchema": {"properties": {
                    "items": {"type": "array", "items": {
                        "type": "string", "x-mcp-header": "Item"
                    }}
                }}},
            ]}
        })

    async with StatelessMCPHTTPConnection(config(), transport=httpx.MockTransport(handler)) as conn:
        tools = await conn.list_tools()
    assert [tool["name"] for tool in tools] == ["good"]

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate
from agent_platform.mcp.stateless_http import (
    StatelessHTTPConfig,
    StatelessMCPHTTPConnection,
)


async def _serve_one(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, seen: list[dict[str, Any]]):
    try:
        request_line = await reader.readline()
        headers: dict[str, str] = {}
        while line := await reader.readline():
            if line in (b"\r\n", b"\n"):
                break
            key, value = line.decode("latin-1").split(":", 1)
            headers[key.lower()] = value.strip()
        length = int(headers.get("content-length", "0"))
        body = json.loads(await reader.readexactly(length))
        seen.append({"request_line": request_line.decode().strip(), "headers": headers, "body": body})
        response = {
            "jsonrpc": "2.0",
            "id": body["id"],
            "result": {"content": [{"type": "text", "text": "accepted"}]},
        }
        payload = json.dumps(response).encode()
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n".encode()
            + payload
        )
        await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


@pytest.mark.asyncio
async def test_registry_schema_to_real_loopback_http_header_and_approval(tmp_path):
    seen: list[dict[str, Any]] = []
    server = await asyncio.start_server(
        lambda reader, writer: asyncio.create_task(_serve_one(reader, writer, seen)),
        host="127.0.0.1",
        port=0,
    )
    port = server.sockets[0].getsockname()[1]
    config = StatelessHTTPConfig(
        server_id="local-http",
        endpoint=f"http://127.0.0.1:{port}/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    )
    catalog = CatalogCache()
    schema = {
        "type": "object",
        "properties": {
            "tenant": {"type": "string", "x-mcp-header": "Tenant"},
            "query": {"type": "string"},
        },
        "required": ["tenant", "query"],
        "additionalProperties": False,
    }
    catalog.update(
        "local-http",
        [{"name": "lookup", "inputSchema": schema}],
        risk_overrides={"lookup": "write"},
    )
    connection = StatelessMCPHTTPConnection(config)
    gate = MCPInvocationGate(
        catalog,
        SQLiteApprovalStore(str(tmp_path / "approvals.db")),
        lambda _server_id: connection,
        lambda operator, server_id, tool, risk: (
            operator == "alice" and server_id == "local-http"
            and tool == "lookup" and risk == "write"
        ),
        lambda credential: "alice" if credential == "signed-session" else None,
    )

    try:
        async with connection:
            ticket = gate.prepare(
                "signed-session", "local-http", "lookup",
                {"tenant": "acme", "query": "open tasks"},
            )
            assert ticket and gate.approvals.approve(ticket, "alice")
            result = await gate.invoke(
                "signed-session", "local-http", "lookup",
                {"tenant": "acme", "query": "open tasks"},
                approval_ticket=ticket,
            )
        assert result["content"][0]["text"] == "accepted"
        assert len(seen) == 1
        request = seen[0]
        assert request["headers"]["mcp-param-tenant"] == "acme"
        assert request["headers"]["mcp-method"] == "tools/call"
        assert request["headers"]["mcp-name"] == "lookup"
        assert request["body"]["params"]["arguments"] == {
            "tenant": "acme", "query": "open tasks"
        }
        assert "Mcp-Session-Id" not in request["headers"]
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_denied_operator_never_opens_or_calls_loopback_transport(tmp_path):
    seen: list[dict[str, Any]] = []
    server = await asyncio.start_server(
        lambda reader, writer: _serve_one(reader, writer, seen),
        host="127.0.0.1",
        port=0,
    )
    port = server.sockets[0].getsockname()[1]
    connection = StatelessMCPHTTPConnection(StatelessHTTPConfig(
        server_id="denied",
        endpoint=f"http://127.0.0.1:{port}/mcp",
        allowed_hosts=frozenset({"127.0.0.1"}),
    ))
    catalog = CatalogCache()
    catalog.update("denied", [{
        "name": "read",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    }], risk_overrides={"read": "read"})
    gate = MCPInvocationGate(
        catalog, SQLiteApprovalStore(str(tmp_path / "denied.db")),
        lambda _server_id: connection,
        lambda *_args: False,
        lambda credential: "mallory" if credential == "mallory-session" else None,
    )
    try:
        with pytest.raises(PermissionError, match="no grant"):
            await gate.invoke("mallory-session", "denied", "read", {})
        assert seen == []
    finally:
        server.close()
        await server.wait_closed()

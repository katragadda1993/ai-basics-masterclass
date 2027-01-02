from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

import pytest

from agent_platform.mcp.sdk_v2_http import MCPv2HTTPConnection


@dataclass
class FakeTool:
    name: str
    input_schema: dict
    description: str = "untrusted description"


class FakeClient:
    protocol_version = "2026-07-28"
    server_info = SimpleNamespace(name="http-fixture")
    server_capabilities = SimpleNamespace(tools=True)

    def __init__(self, pages=None):
        self.pages = pages or []
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    async def list_tools(self, cursor=None):
        self.calls.append(("list", cursor))
        return self.pages.pop(0)

    async def call_tool(self, name, arguments):
        self.calls.append(("call", name, arguments))
        return SimpleNamespace(is_error=False)


def factory_for(client):
    def factory(endpoint):
        assert endpoint == "https://mcp.example.test/mcp"
        return client
    return factory


@pytest.mark.asyncio
async def test_http_sdk_v2_discovery_and_call():
    client = FakeClient([
        SimpleNamespace(tools=[FakeTool("read", {"type": "object"})], next_cursor=None)
    ])
    connection = MCPv2HTTPConnection(
        "remote", "https://mcp.example.test/mcp",
        allowed_hosts=frozenset({"mcp.example.test"}),
        client_factory=factory_for(client),
    )
    async with connection:
        assert connection.protocol_version == "2026-07-28"
        assert [tool["name"] for tool in await connection.list_tools()] == ["read"]
        result = await connection.call_tool("read", {"path": "README.md"})
        assert result.is_error is False
    assert client.calls[-1] == ("call", "read", {"path": "README.md"})


def test_http_rejects_unallowlisted_or_credential_bearing_endpoint():
    with pytest.raises(ValueError, match="not allowlisted"):
        MCPv2HTTPConnection(
            "remote", "https://evil.example/mcp",
            allowed_hosts=frozenset({"mcp.example.test"}),
        )
    with pytest.raises(ValueError, match="without credentials"):
        MCPv2HTTPConnection(
            "remote", "https://user:secret@mcp.example.test/mcp",
            allowed_hosts=frozenset({"mcp.example.test"}),
        )


@pytest.mark.asyncio
async def test_http_discovery_rejects_repeated_cursor():
    client = FakeClient([
        SimpleNamespace(tools=[], next_cursor="again"),
        SimpleNamespace(tools=[], next_cursor="again"),
    ])
    connection = MCPv2HTTPConnection(
        "remote", "https://mcp.example.test/mcp",
        allowed_hosts=frozenset({"mcp.example.test"}),
        client_factory=factory_for(client),
    )
    async with connection:
        with pytest.raises(RuntimeError, match="repeated pagination cursor"):
            await connection.list_tools()


@pytest.mark.asyncio
async def test_http_connection_rejects_use_after_close():
    connection = MCPv2HTTPConnection(
        "remote", "https://mcp.example.test/mcp",
        allowed_hosts=frozenset({"mcp.example.test"}),
        client_factory=factory_for(FakeClient()),
    )
    with pytest.raises(RuntimeError, match="not open"):
        await connection.list_tools()

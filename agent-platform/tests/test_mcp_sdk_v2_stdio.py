from __future__ import annotations

from dataclasses import dataclass

import pytest

from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.sdk_v2_stdio import MCPv2StdioConnection


@dataclass
class FakeParams:
    command: str
    args: list[str]
    cwd: str | None
    env: dict[str, str] | None
    encoding_error_handler: str


@dataclass
class FakeTool:
    name: str
    description: str
    input_schema: dict
    output_schema: dict | None = None


@dataclass
class FakePage:
    tools: list[FakeTool]
    next_cursor: str | None = None


class FakeClient:
    def __init__(self, params, *, read_timeout_seconds):
        self.params = params
        self.timeout = read_timeout_seconds
        self.closed = False
        self.cursors = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def list_tools(self, *, cursor=None):
        self.cursors.append(cursor)
        if cursor is None:
            return FakePage([FakeTool("read_one", "Read one", {"type": "object"})], "page-2")
        return FakePage([FakeTool("read_two", "Read two", {"type": "object"})])

    async def call_tool(self, name, arguments):
        return {"name": name, "arguments": arguments, "is_error": False}


def build_connection(*, root=None, cwd=None, env=None, clients=None):
    made = clients if clients is not None else []

    def client_factory(params, *, read_timeout_seconds):
        client = FakeClient(params, read_timeout_seconds=read_timeout_seconds)
        made.append(client)
        return client

    connection = MCPv2StdioConnection(
        MCPServerConfig("fixture", "stdio", "/usr/bin/python3", ("fixture.py",), cwd, root),
        allowed_commands=frozenset({"/usr/bin/python3"}),
        extra_env=env,
        client_factory=client_factory,
        params_factory=FakeParams,
    )
    return connection, made


@pytest.mark.asyncio
async def test_v2_stdio_discovers_all_pages_and_preserves_tool_schemas():
    connection, clients = build_connection()
    async with connection:
        tools = await connection.list_tools()
        assert [tool["name"] for tool in tools] == ["read_one", "read_two"]
        assert tools[0]["inputSchema"] == {"type": "object"}
        assert clients[0].cursors == [None, "page-2"]
        assert clients[0].params.env is None
        assert clients[0].params.encoding_error_handler == "strict"
    assert clients[0].closed


@pytest.mark.asyncio
async def test_v2_stdio_call_tool_uses_sdk_client_and_arguments():
    connection, _ = build_connection()
    async with connection:
        result = await connection.call_tool("read_one", {"key": "value"})
    assert result == {
        "name": "read_one",
        "arguments": {"key": "value"},
        "is_error": False,
    }


@pytest.mark.asyncio
async def test_v2_stdio_rejects_calls_after_close():
    connection, _ = build_connection()
    with pytest.raises(RuntimeError, match="not open"):
        await connection.list_tools()
    async with connection:
        pass
    with pytest.raises(RuntimeError, match="not open"):
        await connection.call_tool("read_one", {})


def test_v2_stdio_requires_allowlisted_command_and_workspace_scope(tmp_path):
    with pytest.raises(ValueError, match="not allowlisted"):
        MCPv2StdioConnection(
            MCPServerConfig("bad", "stdio", "/tmp/unknown"),
            allowed_commands=frozenset({"/usr/bin/python3"}),
            client_factory=FakeClient,
            params_factory=FakeParams,
        )

    outside = tmp_path.parent / "outside"
    connection = MCPv2StdioConnection(
        MCPServerConfig(
            "escape", "stdio", "/usr/bin/python3",
            cwd=str(outside), workspace_root=str(tmp_path),
        ),
        allowed_commands=frozenset({"/usr/bin/python3"}),
        client_factory=FakeClient,
        params_factory=FakeParams,
    )
    with pytest.raises(ValueError, match="escapes configured workspace"):
        connection._working_directory()


def test_v2_stdio_only_passes_explicit_server_environment():
    connection, clients = build_connection(env={"FIXTURE_TOKEN": "test-only"})
    assert connection.extra_env == {"FIXTURE_TOKEN": "test-only"}
    assert clients == []

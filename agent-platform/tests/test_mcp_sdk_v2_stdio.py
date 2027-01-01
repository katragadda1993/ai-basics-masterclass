from __future__ import annotations

import asyncio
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



class RepeatingCursorClient(FakeClient):
    async def list_tools(self, *, cursor=None):
        self.cursors.append(cursor)
        return FakePage([], "same-cursor")


class EndlessCursorClient(FakeClient):
    async def list_tools(self, *, cursor=None):
        self.cursors.append(cursor)
        return FakePage([], f"cursor-{len(self.cursors)}")


def build_custom_connection(client_type, **kwargs):
    made = []

    def client_factory(params, *, read_timeout_seconds):
        client = client_type(params, read_timeout_seconds=read_timeout_seconds)
        made.append(client)
        return client

    connection = MCPv2StdioConnection(
        MCPServerConfig("fixture", "stdio", "/usr/bin/python3", ("fixture.py",)),
        allowed_commands=frozenset({"/usr/bin/python3"}),
        client_factory=client_factory,
        params_factory=FakeParams,
        **kwargs,
    )
    return connection, made


@pytest.mark.asyncio
async def test_v2_stdio_rejects_repeated_pagination_cursor():
    connection, _ = build_custom_connection(RepeatingCursorClient)
    async with connection:
        with pytest.raises(RuntimeError, match="repeated pagination cursor"):
            await connection.list_tools()


@pytest.mark.asyncio
async def test_v2_stdio_bounds_tool_discovery_page_count():
    connection, clients = build_custom_connection(EndlessCursorClient, max_tool_pages=3)
    async with connection:
        with pytest.raises(RuntimeError, match="page limit"):
            await connection.list_tools()
    assert len(clients[0].cursors) == 3


@pytest.mark.asyncio
async def test_v2_stdio_bounds_total_tool_count():
    connection, _ = build_connection()
    connection.max_tools = 1
    async with connection:
        with pytest.raises(RuntimeError, match="catalog exceeds"):
            await connection.list_tools()


@pytest.mark.parametrize("timeout", [float("nan"), float("inf"), True, 0, -1])
def test_v2_stdio_rejects_non_finite_or_invalid_timeouts(timeout):
    with pytest.raises(ValueError, match="finite number"):
        MCPv2StdioConnection(
            MCPServerConfig("fixture", "stdio", "/usr/bin/python3"),
            allowed_commands=frozenset({"/usr/bin/python3"}),
            timeout_seconds=timeout,
            client_factory=FakeClient,
            params_factory=FakeParams,
        )


@pytest.mark.parametrize("limit", [0, -1, True, 1001])
def test_v2_stdio_rejects_invalid_page_limits(limit):
    with pytest.raises(ValueError, match="max_tool_pages"):
        MCPv2StdioConnection(
            MCPServerConfig("fixture", "stdio", "/usr/bin/python3"),
            allowed_commands=frozenset({"/usr/bin/python3"}),
            max_tool_pages=limit,
            client_factory=FakeClient,
            params_factory=FakeParams,
        )

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name, arguments",
    [
        ("", {}),
        ("x" * 257, {}),
        ("read_one", []),
        ("read_one", {"value": float("nan")}),
        ("read_one", {"value": object()}),
    ],
)
async def test_v2_stdio_rejects_invalid_tool_invocation_inputs(name, arguments):
    connection, clients = build_connection()
    async with connection:
        with pytest.raises(ValueError):
            await connection.call_tool(name, arguments)
    assert clients[0].cursors == []


@pytest.mark.asyncio
async def test_v2_stdio_rejects_oversized_tool_arguments_before_transport():
    connection, clients = build_connection()
    async with connection:
        with pytest.raises(ValueError, match="1 MiB"):
            await connection.call_tool("read_one", {"payload": "x" * (1_048_577)})
    assert clients[0].cursors == []



class BlockingClient(FakeClient):
    def __init__(self, params, *, read_timeout_seconds):
        super().__init__(params, read_timeout_seconds=read_timeout_seconds)
        self.started = asyncio.Event()
        self.cancelled = False

    async def call_tool(self, name, arguments):
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise


@pytest.mark.asyncio
async def test_v2_stdio_timeout_cancels_inflight_tool_call():
    connection, clients = build_custom_connection(
        BlockingClient, timeout_seconds=0.02
    )
    async with connection:
        with pytest.raises(asyncio.TimeoutError):
            await connection.call_tool("slow_tool", {})
    assert clients[0].started.is_set()
    assert clients[0].cancelled


@pytest.mark.asyncio
async def test_v2_stdio_caller_cancellation_reaches_sdk_call():
    connection, clients = build_custom_connection(BlockingClient, timeout_seconds=5)
    async with connection:
        task = asyncio.create_task(connection.call_tool("slow_tool", {}))
        await asyncio.wait_for(clients[0].started.wait(), timeout=1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert clients[0].cancelled


@pytest.mark.parametrize("timeout", [300.001, float("-inf")])
def test_v2_stdio_rejects_timeouts_above_documented_bound(timeout):
    with pytest.raises(ValueError, match="finite number"):
        MCPv2StdioConnection(
            MCPServerConfig("fixture", "stdio", "/usr/bin/python3"),
            allowed_commands=frozenset({"/usr/bin/python3"}),
            timeout_seconds=timeout,
            client_factory=FakeClient,
            params_factory=FakeParams,
        )


@pytest.mark.parametrize(
    "environment",
    [
        {"BAD=NAME": "value"},
        {"BAD-NAME": "value"},
        {"": "value"},
        {"TOKEN": "x" * 8193},
        {f"KEY_{index}": "value" for index in range(65)},
        {"TOKEN": "x" * 65540},
        {"TOKEN": "bad\\x00value"},
    ],
)
def test_v2_stdio_rejects_oversized_or_invalid_server_environment(environment):
    with pytest.raises(ValueError, match="environment"):
        MCPv2StdioConnection(
            MCPServerConfig("fixture", "stdio", "/usr/bin/python3"),
            allowed_commands=frozenset({"/usr/bin/python3"}),
            extra_env=environment,
            client_factory=FakeClient,
            params_factory=FakeParams,
        )

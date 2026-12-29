from __future__ import annotations

from types import SimpleNamespace

import pytest

from agent_platform.mcp.sdk_v2_compat import MCPV2ClientConnection


class FakeV2Client:
    def __init__(self, target, *, read_timeout_seconds):
        self.target = target
        self.timeout = read_timeout_seconds
        self.entered = False
        self.closed = False
        self.cursors = []
        self.call = None

    async def __aenter__(self):
        self.entered = True
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def list_tools(self, *, cursor=None):
        self.cursors.append(cursor)
        if cursor is None:
            return SimpleNamespace(
                tools=[{"name": "read_a", "input_schema": {"type": "object"}}],
                next_cursor="page-2",
            )
        return SimpleNamespace(
            tools=[{"name": "read_b", "input_schema": {"type": "object"}}],
            next_cursor=None,
        )

    async def call_tool(self, name, arguments, *, read_timeout_seconds):
        self.call = (name, arguments, read_timeout_seconds)
        return SimpleNamespace(content=[], is_error=False)


@pytest.mark.asyncio
async def test_v2_adapter_enters_paginates_and_closes_client():
    clients = []

    def factory(target, *, read_timeout_seconds):
        client = FakeV2Client(target, read_timeout_seconds=read_timeout_seconds)
        clients.append(client)
        return client

    adapter = MCPV2ClientConnection(
        "https://example.invalid/mcp", client_factory=factory, timeout_seconds=9
    )
    async with adapter:
        tools = await adapter.list_tools()
        assert [tool["name"] for tool in tools] == ["read_a", "read_b"]
        await adapter.call_tool("read_a", {"id": "x"})

    assert clients[0].entered is True
    assert clients[0].closed is True
    assert clients[0].timeout == 9
    assert clients[0].cursors == [None, "page-2"]
    assert clients[0].call == ("read_a", {"id": "x"}, 9)


@pytest.mark.asyncio
async def test_v2_adapter_rejects_calls_outside_lifecycle():
    adapter = MCPV2ClientConnection("in-process", client_factory=FakeV2Client)
    with pytest.raises(RuntimeError, match="not open"):
        await adapter.list_tools()
    with pytest.raises(RuntimeError, match="not open"):
        await adapter.call_tool("read_a", {})


@pytest.mark.parametrize("timeout", [0, -1, 301, True, float("nan")])
def test_v2_adapter_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError):
        MCPV2ClientConnection("target", client_factory=FakeV2Client, timeout_seconds=timeout)


@pytest.mark.asyncio
async def test_v2_adapter_rejects_repeated_pagination_cursor():
    class RepeatingClient(FakeV2Client):
        async def list_tools(self, *, cursor=None):
            return SimpleNamespace(tools=[], next_cursor="same")

    adapter = MCPV2ClientConnection(
        "in-process", client_factory=RepeatingClient, max_pages=10
    )
    async with adapter:
        with pytest.raises(RuntimeError, match="repeated a pagination cursor"):
            await adapter.list_tools()


@pytest.mark.asyncio
async def test_v2_adapter_enforces_page_limit():
    adapter = MCPV2ClientConnection(
        "in-process", client_factory=FakeV2Client, max_pages=1
    )
    async with adapter:
        with pytest.raises(RuntimeError, match="page limit"):
            await adapter.list_tools()


@pytest.mark.asyncio
async def test_v2_adapter_rejects_double_enter_and_malformed_pages():
    class MalformedClient(FakeV2Client):
        async def list_tools(self, *, cursor=None):
            return SimpleNamespace(tools=None, next_cursor=None)

    adapter = MCPV2ClientConnection("in-process", client_factory=MalformedClient)
    async with adapter:
        with pytest.raises(RuntimeError, match="already open"):
            await adapter.__aenter__()
        with pytest.raises(RuntimeError, match="tools must be a list"):
            await adapter.list_tools()


@pytest.mark.asyncio
async def test_v2_adapter_rejects_invalid_tool_arguments():
    adapter = MCPV2ClientConnection("in-process", client_factory=FakeV2Client)
    async with adapter:
        with pytest.raises(ValueError, match="non-empty"):
            await adapter.call_tool(" ", {})
        with pytest.raises(ValueError, match="mapping"):
            await adapter.call_tool("read_a", None)


@pytest.mark.asyncio
async def test_v2_adapter_rejects_non_json_arguments_before_transport():
    client = FakeV2Client("in-process", read_timeout_seconds=15)
    adapter = MCPV2ClientConnection(
        "in-process",
        client_factory=lambda *args, **kwargs: client,
    )
    async with adapter:
        with pytest.raises(ValueError, match="non-finite"):
            await adapter.call_tool("write", {"value": float("nan")})
        with pytest.raises(ValueError, match="keys must be strings"):
            await adapter.call_tool("write", {1: "invalid"})
        with pytest.raises(ValueError, match="JSON-compatible"):
            await adapter.call_tool("write", {"value": object()})
        assert client.call is None


@pytest.mark.asyncio
async def test_v2_adapter_bounds_argument_payload_before_transport():
    client = FakeV2Client("in-process", read_timeout_seconds=15)
    adapter = MCPV2ClientConnection(
        "in-process",
        client_factory=lambda *args, **kwargs: client,
    )
    async with adapter:
        with pytest.raises(ValueError, match="256 KiB"):
            await adapter.call_tool("write", {"value": "x" * (256 * 1024)})
        assert client.call is None


@pytest.mark.parametrize(
    "arguments",
    [
        {"left": (shared := {"value": 1}), "right": shared},
        {"left": (shared_list := [1, 2]), "right": shared_list},
        {"left": (shared_tuple := (1, 2)), "right": shared_tuple},
        {"outer": [{"shared": (nested := {"ok": True})}, nested]},
    ],
)
def test_v2_argument_validation_accepts_shared_acyclic_references(arguments):
    assert MCPV2ClientConnection._validate_arguments(arguments) == arguments


def test_v2_argument_validation_rejects_direct_and_indirect_cycles():
    direct: dict[str, object] = {}
    direct["self"] = direct
    with pytest.raises(ValueError, match="cyclic reference"):
        MCPV2ClientConnection._validate_arguments(direct)

    parent: list[object] = []
    child = {"parent": parent}
    parent.append(child)
    with pytest.raises(ValueError, match="cyclic reference"):
        MCPV2ClientConnection._validate_arguments({"cycle": parent})


def test_v2_argument_validation_rejects_tuple_list_cycle():
    cycle_list: list[object] = []
    cycle_tuple = (cycle_list,)
    cycle_list.append(cycle_tuple)
    with pytest.raises(ValueError, match="cyclic reference"):
        MCPV2ClientConnection._validate_arguments({"cycle": cycle_tuple})

from __future__ import annotations

import pytest

from agent_platform.mcp.sdk_v2_compat import MCPV2ClientConnection


@pytest.mark.asyncio
async def test_list_tools_collects_all_pages_in_server_order():
    class Tool:
        def __init__(self, name: str):
            self.name = name

    class Page:
        def __init__(self, names: list[str], next_cursor: str | None):
            self.tools = [Tool(name) for name in names]
            self.next_cursor = next_cursor

    class Client:
        def __init__(self):
            self.cursors = []

        async def list_tools(self, *, cursor=None):
            self.cursors.append(cursor)
            if cursor is None:
                return Page(["read_one"], "page-2")
            if cursor == "page-2":
                return Page(["read_two"], "page-3")
            if cursor == "page-3":
                return Page(["read_three"], None)
            raise AssertionError("unexpected cursor")

    connection = MCPV2ClientConnection(object(), max_pages=3)
    client = Client()
    connection._client = client

    tools = await connection.list_tools()

    assert [tool.name for tool in tools] == ["read_one", "read_two", "read_three"]
    assert client.cursors == [None, "page-2", "page-3"]


@pytest.mark.asyncio
async def test_list_tools_rejects_empty_cursor_without_an_extra_request():
    class Page:
        tools = []
        next_cursor = ""

    class Client:
        calls = 0

        async def list_tools(self, *, cursor=None):
            self.calls += 1
            return Page()

    connection = MCPV2ClientConnection(object())
    client = Client()
    connection._client = client

    with pytest.raises(RuntimeError, match="invalid pagination cursor"):
        await connection.list_tools()

    assert client.calls == 1


@pytest.mark.asyncio
async def test_list_tools_rejects_repeated_cursor_before_requesting_it_again():
    class Page:
        tools = []
        next_cursor = "same-cursor"

    class Client:
        def __init__(self):
            self.cursors = []

        async def list_tools(self, *, cursor=None):
            self.cursors.append(cursor)
            return Page()

    connection = MCPV2ClientConnection(object(), max_pages=10)
    client = Client()
    connection._client = client

    with pytest.raises(RuntimeError, match="repeated a pagination cursor"):
        await connection.list_tools()

    assert client.cursors == [None, "same-cursor"]


@pytest.mark.asyncio
async def test_list_tools_enforces_page_limit_without_fetching_an_extra_page():
    class Page:
        tools = []
        next_cursor = "next"

    class Client:
        def __init__(self):
            self.cursors = []

        async def list_tools(self, *, cursor=None):
            self.cursors.append(cursor)
            return Page()

    connection = MCPV2ClientConnection(object(), max_pages=2)
    client = Client()
    connection._client = client

    with pytest.raises(RuntimeError, match="exceeded the configured page limit"):
        await connection.list_tools()

    assert client.cursors == [None, "next"]


@pytest.mark.asyncio
async def test_list_tools_rejects_malformed_page_without_following_cursor():
    class Page:
        tools = None
        next_cursor = "should-not-be-used"

    class Client:
        calls = 0

        async def list_tools(self, *, cursor=None):
            self.calls += 1
            return Page()

    connection = MCPV2ClientConnection(object())
    client = Client()
    connection._client = client

    with pytest.raises(RuntimeError, match="malformed page"):
        await connection.list_tools()

    assert client.calls == 1

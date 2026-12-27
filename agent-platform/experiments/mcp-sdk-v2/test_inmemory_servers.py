"""SDK v2 in-memory integration contracts for two independent MCP servers.

These tests exercise the official Client/server stack without credentials,
subprocesses, network access, or real GitHub side effects. The GitHub-shaped
fixture is deliberately a local mock, not the official GitHub MCP server.
"""
from __future__ import annotations

import pytest

from mcp import Client
from mcp.server import MCPServer


@pytest.fixture
def local_test_server() -> MCPServer:
    server = MCPServer("local-test-fixture")

    @server.tool()
    def echo(value: str) -> str:
        """Return a caller-supplied value for local contract testing."""
        return value

    return server


@pytest.fixture
def github_shaped_server() -> MCPServer:
    server = MCPServer("github-shaped-local-fixture")

    @server.tool()
    def get_repository(owner: str, name: str) -> dict[str, str]:
        """Read a deterministic repository fixture; performs no remote request."""
        return {
            "full_name": f"{owner}/{name}",
            "default_branch": "main",
            "visibility": "private",
        }

    return server


@pytest.mark.asyncio
async def test_local_server_discovery_schema_and_read_call(local_test_server: MCPServer):
    async with Client(local_test_server, raise_exceptions=True) as client:
        listing = await client.list_tools()
        assert [tool.name for tool in listing.tools] == ["echo"]
        schema = listing.tools[0].input_schema
        assert schema["type"] == "object"
        assert schema["properties"]["value"]["type"] == "string"

        result = await client.call_tool("echo", {"value": "offline"})
        assert result.is_error is not True
        assert result.structured_content == {"result": "offline"}


@pytest.mark.asyncio
async def test_github_shaped_server_is_independent_and_read_only(
    github_shaped_server: MCPServer,
):
    async with Client(github_shaped_server, raise_exceptions=True) as client:
        listing = await client.list_tools()
        assert [tool.name for tool in listing.tools] == ["get_repository"]

        result = await client.call_tool(
            "get_repository", {"owner": "example", "name": "sample"}
        )
        assert result.is_error is not True
        assert result.structured_content == {
            "result": {
                "full_name": "example/sample",
                "default_branch": "main",
                "visibility": "private",
            }
        }


@pytest.mark.asyncio
async def test_schema_validation_rejects_wrong_argument_type(
    local_test_server: MCPServer,
):
    async with Client(local_test_server, raise_exceptions=True) as client:
        with pytest.raises(Exception):
            await client.call_tool("echo", {"value": 42})


@pytest.mark.asyncio
async def test_unknown_tool_is_rejected_by_protocol_client(
    local_test_server: MCPServer,
):
    async with Client(local_test_server, raise_exceptions=True) as client:
        with pytest.raises(Exception):
            await client.call_tool("delete_everything", {})

@pytest.mark.asyncio
async def test_low_level_server_paginates_tools_with_opaque_cursors():
    """Exercise real multi-page tools/list through the SDK v2 Client."""
    from mcp import types
    from mcp.server import Server, ServerRequestContext

    names = ["lookup_alpha", "lookup_beta", "lookup_gamma"]
    cursors_seen: list[str | None] = []

    async def list_tools(
        ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        cursor = params.cursor if params is not None else None
        cursors_seen.append(cursor)
        offsets = {None: 0, "opaque:page-two": 1, "opaque:page-three": 2}
        if cursor not in offsets:
            raise ValueError("unknown cursor")
        offset = offsets[cursor]
        page = [
            types.Tool(
                name=names[offset],
                description="Read-only pagination fixture",
                input_schema={"type": "object", "properties": {}},
            )
        ]
        next_cursor = (
            "opaque:page-two" if offset == 0
            else "opaque:page-three" if offset == 1
            else None
        )
        return types.ListToolsResult(tools=page, next_cursor=next_cursor)

    server = Server("paginated-tools-fixture", on_list_tools=list_tools)
    async with Client(server, raise_exceptions=True) as client:
        collected: list[str] = []
        cursor: str | None = None
        while True:
            page = await client.list_tools(cursor=cursor)
            collected.extend(tool.name for tool in page.tools)
            if page.next_cursor is None:
                break
            cursor = page.next_cursor

    assert collected == names
    assert cursors_seen == [None, "opaque:page-two", "opaque:page-three"]


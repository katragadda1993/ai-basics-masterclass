"""Credential-free stdio MCP server used by transport integration tests."""

from mcp.server import MCPServer

server = MCPServer("agent-platform-stdio-test")


@server.tool()
async def echo(message: str) -> str:
    """Return a prefixed copy of the supplied message."""
    return f"echo:{message}"


@server.tool()
async def wait(seconds: float) -> str:
    """Wait for a bounded number of seconds; used to test client deadlines."""
    import asyncio

    if not 0 <= seconds <= 5:
        raise ValueError("seconds must be between 0 and 5")
    await asyncio.sleep(seconds)
    return "wait:complete"


if __name__ == "__main__":
    server.run(transport="stdio")

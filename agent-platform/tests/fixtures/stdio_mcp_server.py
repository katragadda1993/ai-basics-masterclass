"""Credential-free stdio MCP server used by transport integration tests."""

from mcp.server import MCPServer

server = MCPServer("agent-platform-stdio-test")


@server.tool()
async def echo(message: str) -> str:
    """Return a prefixed copy of the supplied message."""
    return f"echo:{message}"


if __name__ == "__main__":
    server.run(transport="stdio")

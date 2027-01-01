from mcp.server import MCPServer

mcp = MCPServer("agent-platform-stdio-fixture", log_level=None)


@mcp.tool()
def add(left: int, right: int) -> int:
    """Add two integers for the SDK v2 stdio integration test."""
    return left + right


if __name__ == "__main__":
    mcp.run()

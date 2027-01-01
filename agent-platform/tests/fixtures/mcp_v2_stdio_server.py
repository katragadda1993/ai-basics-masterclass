import asyncio

from mcp.server import MCPServer

mcp = MCPServer("agent-platform-stdio-fixture", log_level=None)


@mcp.tool()
def add(left: int, right: int) -> int:
    """Add two integers for the SDK v2 stdio integration test."""
    return left + right


@mcp.tool()
async def wait_a_bit(delay_seconds: float) -> str:
    """Wait briefly so the host can exercise request timeout behavior."""
    await asyncio.sleep(delay_seconds)
    return "finished"


if __name__ == "__main__":
    mcp.run()

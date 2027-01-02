import asyncio
from pathlib import Path

from mcp.server import MCPServer

mcp = MCPServer("agent-platform-stdio-fixture", log_level=None)


@mcp.tool()
def add(left: int, right: int) -> int:
    """Add two integers for the SDK v2 stdio integration test."""
    return left + right


@mcp.tool()
async def wait_a_bit(delay_seconds: float, started_marker: str | None = None) -> str:
    """Wait briefly; optionally write a marker once the request is executing."""
    if started_marker is not None:
        Path(started_marker).write_text("started", encoding="utf-8")
    await asyncio.sleep(delay_seconds)
    return "finished"


if __name__ == "__main__":
    mcp.run()

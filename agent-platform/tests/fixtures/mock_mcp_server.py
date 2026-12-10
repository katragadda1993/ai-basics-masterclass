"""Credential-free MCP server fixture used by stdio integration tests."""
from mcp.server import MCPServer

mcp = MCPServer("agent-platform-test-server", version="0.1.0")

@mcp.tool()
def add_numbers(left: int, right: int) -> int:
    """Add two integers and return the sum."""
    return left + right

@mcp.tool()
def wait_for_timeout() -> str:
    """Block long enough to exercise client-side deadline handling."""
    import time
    time.sleep(2)
    return "finished"

@mcp.resource("test://status")
def status() -> str:
    """Return a deterministic test status."""
    return "ready"

@mcp.prompt()
def summarize(topic: str) -> str:
    """Return a prompt template for a topic."""
    return f"Summarize this topic: {topic}"

if __name__ == "__main__":
    mcp.run()

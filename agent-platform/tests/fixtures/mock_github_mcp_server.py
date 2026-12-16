"""Credential-free GitHub-shaped MCP fixture; no GitHub credentials or network access."""
from mcp.server import MCPServer

mcp = MCPServer("github-contract-fixture", version="0.1.0")


@mcp.tool()
def get_repository(owner: str, name: str) -> dict[str, str]:
    """Read repository metadata from the deterministic GitHub contract fixture."""
    if not owner or not name:
        raise ValueError("owner and name are required")
    return {
        "full_name": f"{owner}/{name}",
        "default_branch": "main",
        "visibility": "private",
    }


@mcp.tool()
def list_issues(owner: str, name: str, state: str = "open") -> list[dict[str, str]]:
    """List fixture issues; this is a read-only operation."""
    if state not in {"open", "closed", "all"}:
        raise ValueError("unsupported state")
    return [{"number": "7", "title": "Fixture issue", "state": "open"}]


@mcp.tool()
def create_issue(owner: str, name: str, title: str, body: str = "") -> dict[str, str]:
    """Create a fixture issue; included to test write classification at the host layer."""
    return {"url": f"https://github.com/{owner}/{name}/issues/999", "title": title, "body": body}


if __name__ == "__main__":
    mcp.run()

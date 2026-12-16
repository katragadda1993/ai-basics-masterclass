"""Credential-free GitHub-shaped MCP fixture; state remains in process memory."""
from __future__ import annotations
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("github-contract-fixture")
_REPOSITORY = {"owner": "example", "name": "sample", "default_branch": "main", "private": False}
_ISSUES: list[dict[str, object]] = []

@mcp.tool(annotations={"readOnlyHint": True})
def get_repository(owner: str, name: str) -> dict[str, object]:
    """Read repository metadata from the local fixture."""
    if owner != _REPOSITORY["owner"] or name != _REPOSITORY["name"]:
        raise ValueError("repository not found")
    return dict(_REPOSITORY)

@mcp.tool(annotations={"readOnlyHint": True})
def list_issues(owner: str, name: str) -> list[dict[str, object]]:
    """Read issues from the local fixture."""
    if owner != _REPOSITORY["owner"] or name != _REPOSITORY["name"]:
        raise ValueError("repository not found")
    return [dict(issue) for issue in _ISSUES]

@mcp.tool()
def create_issue(owner: str, name: str, title: str, body: str = "") -> dict[str, object]:
    """Create an issue in memory; never contacts GitHub."""
    if owner != _REPOSITORY["owner"] or name != _REPOSITORY["name"]:
        raise ValueError("repository not found")
    if not title.strip():
        raise ValueError("title must not be empty")
    issue = {"number": len(_ISSUES) + 1, "title": title, "body": body, "state": "open"}
    _ISSUES.append(issue)
    return dict(issue)

if __name__ == "__main__":
    mcp.run(transport="stdio")

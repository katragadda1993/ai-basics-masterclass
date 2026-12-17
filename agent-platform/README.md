# Local Agent Platform — security core

This folder contains the standalone product implementation. The current deliverable is an **early MCP security-core slice**, not a complete installable application.

## Current implementation

- Typed Python package and pinned direct dependencies.
- MCP stdio subprocess adapter using the official Python SDK.\n- Transport-neutral connection/lifecycle protocols so alternate transports can be added without moving executable/network policy into the registry.
- Deterministic tool catalog with operator-owned risk labels.
- JSON Schema argument validation before invocation.
- Durable SQLite approval tickets bound to server, tool and canonical arguments; expiry and single-use consumption.
- Credential-free local GitHub-shaped MCP fixture.

## Install and run focused tests

Requires Python 3.11+ and pip.

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
pytest -q
```

Windows activation: `.venv\Scripts\activate`.

The GitHub-shaped fixture is local-only; it is **not** the official GitHub MCP server and does not configure GitHub access.

## Security boundary

MCP tool annotations and descriptions are untrusted metadata. The host never grants access from those fields. An operator must classify each tool using `CatalogCache.update(..., risk_overrides=...)`; tools default to `write`. Grants are exact to operator, server ID, tool name and risk; a grant for one tool cannot authorize another tool on the same server. Write calls create an approval ticket; the ticket is consumed atomically before the external call and cannot be replayed.

```python
catalog.update(
    "my-server",
    discovered_tools,
    risk_overrides={"list_records": "read", "update_record": "write"},
)
```

Do not mark a tool read-only unless its behavior has been independently reviewed. An MCP server can lie about annotations, return malicious content, or change behavior after discovery.

## Known limitations

- No web UI, task engine, model gateway, Docker deployment, VS Code extension or native execution sandbox yet.
- Stdio adapter only; Streamable HTTP, OAuth, server lifecycle manager, resource/prompt APIs and pagination are not implemented in this slice.
- No secure OS keychain integration or authenticated approval operator UI.
- Direct dependency versions are pinned, but a generated transitive lockfile has not yet been produced.
- The connector environment can write and read GitHub files but cannot run this repository's Python test suite. Run the commands above in a local checkout before relying on the package.

No hosted CI configuration is added.
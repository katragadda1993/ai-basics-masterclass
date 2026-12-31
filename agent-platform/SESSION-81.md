# Session 81 — Real MCP SDK v2 stdio transport contracts

Date: 2026-12-31

## Repository inspection

Inspected the latest main-branch commits, Session 80 handoff, isolated MCP SDK v2 probe, existing in-memory server contracts, and production v2 compatibility adapter. The production dependency remains pinned to MCP SDK v1.30.1; this session did not alter production dependency resolution.

## Current public SDK check

The official MCP Python SDK release page was checked again on 2026-12-31. It continues to list v2.4.1, published 2026-12-21, as the newest v2 release. Official SDK documentation confirms that stdio is the local subprocess transport, with the host launching the server and exchanging protocol messages over stdin/stdout:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/run/
- https://py.sdk.modelcontextprotocol.io/

## Shipped artifact

Added `experiments/mcp-sdk-v2/test_stdio_transport.py` with three real subprocess contracts:
- Launch a local MCPServer through `StdioServerParameters`, discover tools/schema and make a read-only echo call.
- Cancel a long-running tool request and assert cancellation propagates to the client boundary.
- Exit and relaunch the child process in separate client contexts.

Updated `experiments/mcp-sdk-v2/README.md` with the test command, coverage boundaries and explicit limitation that cancellation at the client boundary does not prove third-party external work has stopped.

Commits:
- `2798bbb8d5e7fc7d97258730fd410f0de58a954b` — test implementation.
- `eb2c11732bc2b3ceddbdae6c7bd8a25881019029` — experiment documentation.

Both changed files were fetched from GitHub after commit. Their blob SHAs were verified:
- Test: `6b53a01ec1a21643ec0138ae5286e48d4aa5e7cd`
- README: `232f2608ad3c397f25d0d8dfcf554cad0e6ae568`

## Design alternatives

1. In-memory tests only — fast but do not exercise OS process startup, stdio framing or child cleanup.
2. A real local subprocess contract — selected for the next smallest meaningful transport boundary.
3. A remote HTTP server test — deferred; it adds network/session variables and does not close the local stdio gap.

The subprocess test remains credential-free and does not invoke external services.

## Verification

- Latest repository and prior-session inspection: completed.
- Official SDK documentation/release lookup: completed.
- Test and README commits: succeeded.
- GitHub post-commit read-back: succeeded.
- Python/pytest execution, Ruff, mypy, dependency audit and clean-install test: not run in this connector-only execution environment. No runtime test pass count is claimed.

Run locally:

```bash
cd agent-platform/experiments/mcp-sdk-v2
uv sync --extra dev
uv run pytest -q test_probe.py test_inmemory_servers.py test_stdio_transport.py
```

## Risks and benchmark impact

- The cancellation test verifies propagation to the SDK client/stdio request boundary, not cancellation of arbitrary external work started by a third-party server.
- Child-process cleanup/relaunch is exercised through SDK client context management; no process-kill failure injection is included yet.
- Production remains on SDK v1.30.1. No SDK v2 migration is claimed.
- No general coding or Linux kernel benchmark was run; benchmark results are unchanged.
- No hosted CI was added.

## Next milestone

Run this suite in an isolated Python 3.11+ environment with the locked SDK v2 dependencies. Then add failure-injection for abrupt child exit and reconnect/relaunch, and only after that evaluate the corresponding production host integration without weakening approval and grant enforcement.

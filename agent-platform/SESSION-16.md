# Session 16 — transport-neutral MCP connection contracts

Date: 2026-12-17

## Repository inspection

Re-read `agent-platform/README.md`, `STATUS.md`, `IMPLEMENTATION-MATRIX.md`, the current MCP registry, stdio adapter, package metadata and existing test layout. The previous milestone added the multi-server registry but its factory/manager/connection boundary was typed as `Any` and depended on a concrete async-context-manager shape.

## Shipped

- `agent-platform/agent_platform/mcp/connection_protocol.py`
  - Runtime-checkable structural protocol for tool discovery and invocation.
  - Separate async manager lifecycle protocol.
  - Explicit factory protocol, preserving application-owned executable/endpoint policy.
- `agent-platform/agent_platform/mcp/registry.py`
  - Registry factory, manager and active connection now use the transport-neutral contracts rather than `Any`.
- `agent-platform/tests/test_mcp_connection_protocol.py`
  - In-memory adapter verifies structural compatibility without launching a process.
- Updated `README.md`, `STATUS.md` and `IMPLEMENTATION-MATRIX.md`.

## Design trade-off

Compared:
1. Keep registry coupled to SDK v1 concrete types — rejected because every transport requires registry changes.
2. Let registry construct transport clients — rejected because executable/network allowlisting would drift into lifecycle code.
3. Narrow structural contracts plus mandatory injected factory — selected. It makes stdio, Streamable HTTP and in-memory test adapters substitutable while leaving policy outside the registry.

Failure/security considerations: protocols grant no authority; discovered tool metadata stays untrusted; operator-owned risk labels and secure dispatch remain the authorization boundary. The existing per-server lock still serializes lifecycle transitions. No automatic retries were added, avoiding duplicate process-start or tool side effects.

## Verification

- GitHub writes: succeeded.
- Read-back: all six changed implementation/test/status/documentation paths fetched successfully; protocol and test content markers verified.
- Local pytest/Ruff/mypy/package install: **not run**; no local Python execution environment is available through the GitHub connector.
- Pass/fail counts: **not available**. No test pass is claimed.
- Hosted CI: not added.

## Exact changed paths

- `agent-platform/agent_platform/mcp/connection_protocol.py`
- `agent-platform/agent_platform/mcp/registry.py`
- `agent-platform/tests/test_mcp_connection_protocol.py`
- `agent-platform/README.md`
- `agent-platform/STATUS.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`
- `agent-platform/SESSION-16.md`

## Commits

- `03be8f9c05c8dd4aaabd67f85bbc9d2fb05d7123` — add connection contracts
- `9a188b80b817637cc74efa17fc85eec0a66f397b` — type registry against contracts
- `9fb0e9fdd58c99ba81e6454f7fb5ce2073e9d70c` — add contract test
- `a859fc9c48efc1134b5e2ef54ce572b6e34e228d` — update status
- `276eaca0d07287c02f959e5dd285c31360535523` — update matrix
- `0153d9614074a7125217ba95d3501e3b227090c9` — update README
- Session report commit is recorded after this file is created.

## MCP protocol compatibility

The official 2026-07-28 MCP specification describes Streamable HTTP as POST requests with JSON or request-scoped SSE responses and transport-specific cancellation. This session adds an abstraction only; it does not implement Streamable HTTP, OAuth, or claim compatibility with the MCP SDK v2. The project remains pinned to `mcp==1.26.0`.

Reference: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx (published 2026-07-28).

## Benchmark impact

No coding benchmark or Linux kernel benchmark was run. No model success, token, latency or Cursor comparison is claimed. This change makes transport implementations testable behind a stable seam; no measured performance gain yet.

## Remaining risks

- No runtime execution of tests or clean install.
- No Streamable HTTP/OAuth adapter, durable registry config, server reconnect supervisor, pagination/progress, resources/prompts or capability-change subscriptions.
- Authenticated approval inbox and browser-side CSRF protection remain incomplete; browser-facing consequential invocation remains disabled.
- No model gateway, repository coding workflow, web UI, Docker packaging or VS Code extension yet.
- No official GitHub MCP server is connected; the credential-free GitHub-shaped fixture remains a mock.

## Next smallest milestone

Implement and contract-test a Streamable HTTP transport adapter behind the new protocol boundary, starting with the documented supported protocol revision and a strict URL/Origin/network policy. Preserve explicit legacy compatibility tests and do not claim support until a real local test server passes.

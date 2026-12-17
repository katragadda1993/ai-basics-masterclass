# Session 17 — Streamable HTTP MCP transport slice

Date: 2026-12-17

## Repository inspection

Inspected the latest STATUS.md, session 16, MCP connection protocol, stdio SDK adapter, registry, package metadata, test suite and implementation matrix. Session 16 identified a Streamable HTTP adapter as the next smallest milestone.

## Shipped

- agent-platform/agent_platform/mcp/http_client.py: official MCP Python SDK v1 Streamable HTTP adapter; exact hostname allowlist; HTTPS for remote hosts; literal loopback-only cleartext HTTP; rejects URL user-info, query and fragment; validates headers; bounds timeouts; async cleanup; implements shared connection protocol.
- agent-platform/agent_platform/mcp/registry.py: registry config accepts stdio or HTTP config while preserving mandatory injected policy factory.
- agent-platform/tests/test_mcp_http_client.py: positive and negative endpoint-policy tests plus structural protocol compatibility test.
- agent-platform/docs/MCP_STREAMABLE_HTTP.md.
- Updated pyproject.toml, README.md and IMPLEMENTATION-MATRIX.md.

## Design decision

Three options considered: migrate every adapter to SDK v2 now (deferred due to breaking changes); hand-roll HTTP JSON-RPC (rejected due to duplicated protocol logic); add official SDK v1 HTTP transport behind the current seam and raise the v1 pin (selected).

The SDK pin moved from mcp 1.26.0 to 1.30.0, retaining v1 APIs while taking the maintenance release's same-origin redirect behavior. SDK v2 supports the 2026-07-28 protocol but requires a separate migration.

## Security and recovery

- Credentials belong in secret-resolver-provided headers, not endpoint URLs.
- Same-origin redirect behavior is a security dependency because cross-origin redirects can expose custom authorization headers.
- Exact hostname grants do not independently stop DNS rebinding or a permitted hostname resolving to private infrastructure. Enforce outbound egress policy at the runtime/network boundary.
- No automatic retry was added: retries around side-effecting tool calls could duplicate actions.
- HTTP discovery grants no tool permission; operator policy and secure dispatch remain authoritative.

## Verification

- GitHub writes: succeeded.
- Local pytest/Ruff/mypy/package install: NOT run.
- Live local HTTP MCP server, redirect regression and end-to-end registry integration: NOT run.
- Pass/fail counts: unavailable. No test pass is claimed.
- Hosted CI: not added.

## Exact changed paths

- agent-platform/agent_platform/mcp/http_client.py
- agent-platform/agent_platform/mcp/registry.py
- agent-platform/tests/test_mcp_http_client.py
- agent-platform/docs/MCP_STREAMABLE_HTTP.md
- agent-platform/pyproject.toml
- agent-platform/IMPLEMENTATION-MATRIX.md
- agent-platform/README.md
- agent-platform/STATUS.md

## Commits

- 1ce51ce5153e278c84772f4b306fa27f1ab70f43 — HTTP adapter
- 4ec00438194171b6331731cce96cb7085a524749 — endpoint tests
- ddb951a8f20b13a39743985154b1fc410f5e58e8 — security documentation
- fa0914a8b65af82d9e96941ae8de0c806ef0e744 — MCP SDK v1 maintenance pin
- 0371757fe56522d0861933278f2d582ee0b8ddff — registry config union
- c558cdaed32dbd94f8b77bdb1619f704af6700cc — protocol test
- fd6539d4007e6384e38ac7acea826701115bf06c — implementation matrix
- c8ba6130db8582bc273c6c14a819f9c8e7106a6f — README
- 2088a2d1ee686c02424be8f1dd462b9cd9c9c467 — status ledger

## Current public compatibility references

- SDK releases: https://github.com/modelcontextprotocol/python-sdk/releases
- SDK v2 migration: https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md
- MCP 2026-07-28 Streamable HTTP: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- CVE-2026-116685 redirect credential-leak advisory: https://osv.dev/vulnerability/GHSA-5h93-6whr-6q8j

## Benchmark impact

No benchmark executed. No task success, latency, token savings or Cursor comparison is claimed.

## Remaining risks

No live HTTP integration test, OAuth lifecycle, egress/DNS-rebinding defense, resources/prompts/pagination/progress, reconnect supervisor, UI, local quality gate or runnable full product. The adapter is experimental until runtime tests pass.

## Next smallest milestone

Add a local Streamable HTTP MCP fixture and test the complete lifecycle through MCPServerRegistry, including timeout, disconnect/reconnect and same-origin redirect behavior. Then implement resources/prompts and pagination. Do not claim 2026-07-28 stateless support until SDK v2 migration is complete.

## Follow-up hardening before close

- Code review found that a valid endpoint with no explicit path was being rejected. Removed that unnecessary restriction and added a regression test for a root endpoint.
- Commits: implementation 9ee98ecd68bd650487a3e05a6d5a2de5115e90c9; test c2bf4cf89fd907dbc75dbeedda376c90dacde6c3; status update 5ff99ecf10d07def0cec1de02d7e778b1d5d1ef0.
- Re-read the HTTP adapter and test file after the changes; both returned blob SHAs match the write results. Runtime tests remain NOT run.

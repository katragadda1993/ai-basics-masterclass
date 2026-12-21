# Session 49 — Make catalog state authoritative at MCP dispatch

Date: 2026-12-21

## Repository inspection

Inspected the latest implementation matrix, secure dispatcher, approval store, catalog cache, registry and existing dispatch/approval tests. The low-level dispatcher correctly compares a supplied trusted policy fingerprint, but its public call shape still accepts both risk and fingerprint from its caller. That leaves correctness dependent on every caller consistently sourcing those values from the trusted catalog.

## Shipped vertical slice

Added `dispatch_catalog_tool()` in `agent_platform/mcp/secure_dispatch.py`.

The new boundary:
1. Resolves the tool from the current catalog.
2. Derives risk from the operator-owned catalog risk override (unknown labels fail closed).
3. Validates model-supplied arguments against the current JSON Schema.
4. Obtains the current catalog fingerprint internally.
5. Invokes the existing grant and one-time approval gate using those derived values.

Callers of this API cannot provide or override the risk classification or policy fingerprint. Invalid catalog entries and invalid arguments are denied before the invocation callback.

Added `tests/test_catalog_dispatch_boundary.py` with three regressions:
- A catalog definition change after approval blocks invocation.
- Invalid arguments are rejected before invocation.
- The operator's risk override controls whether approval is required.

Updated `IMPLEMENTATION-MATRIX.md` to distinguish the new API from the remaining migration of production call sites.

## Design alternatives considered

1. Keep accepting risk and fingerprint from every caller — rejected because it spreads a security invariant across all call sites.
2. Move every MCP invocation into the catalog class — rejected because it couples catalog validation to approval persistence and transport execution.
3. Add a small dispatch façade that resolves trusted catalog metadata and delegates to the existing gate — selected; it centralizes the invariant while preserving module boundaries.

## Adversarial and recovery analysis

- Model-provided tool names and arguments remain untrusted; tool lookup and schema validation happen before dispatch.
- A stale approval is denied when the current catalog digest differs.
- Operator risk overrides are included in the catalog fingerprint and select the approval requirement.
- Unknown tool/risk/catalog states fail closed.
- The one-use ticket is still consumed before remote execution; a timeout after a remote side effect remains an ambiguous outcome and must not trigger an automatic retry.
- The low-level `secure_dispatch()` remains available for trusted internal use. Production invocation call sites must be migrated or explicitly audited before external MCP invocation is enabled.

## Current MCP protocol lookup

The official MCP site identifies protocol revision `2026-07-28` as current. Its stateless Streamable HTTP transport uses per-request POST, request-scoped SSE where applicable, removes protocol-level HTTP sessions and the standalone GET stream, and treats closing a response stream as cancellation. Tool list change notifications use `subscriptions/listen`. The compatibility adapter must therefore remain version-aware rather than silently treating SDK-v1 transport behavior as current-protocol conformance.

References:
- https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx

## Verification

GitHub repository connector actions:
- Read the current source and test files before editing.
- Committed the catalog-derived dispatch helper.
- Added the focused regression test file.
- Updated the implementation matrix.
- Runtime read-back of the final source, test and matrix is required before treating the repository edit as verified.

Execution environment:
- No repository checkout or shell execution was available through the connected GitHub actions.
- pytest, Ruff, mypy, dependency audit, secret scan and live MCP integration tests were not run.
- No test pass count is claimed.

Suggested local commands:

```bash
cd agent-platform
pytest -q tests/test_catalog_dispatch_boundary.py tests/test_secure_dispatch.py
pytest -q tests
ruff check agent_platform tests
mypy agent_platform
```

## Benchmark impact

No general coding or Linux kernel benchmark was run. This change improves the security boundary design and adds executable regression cases; no benchmark score, token reduction, latency improvement or model comparison is claimed.

## Remaining risks

- Production MCP tool invocation call sites have not yet been migrated to `dispatch_catalog_tool()`.
- The low-level dispatcher remains callable with caller-supplied risk/fingerprint.
- No real MCP server process was exercised.
- Durable audit integration, authenticated browser approval inbox/CSRF, OAuth, remote egress enforcement and current-protocol end-to-end tests remain incomplete.
- GitHub MCP credentials/server are not configured; no authenticated GitHub MCP access is claimed.
- The web UI, Docker installation, repository coding workflow and VS Code extension remain incomplete.

## Next milestone

Find and migrate every production invocation path to `dispatch_catalog_tool()`, then add a local MCP subprocess integration proving that stale catalog approval and invalid arguments prevent the server from receiving a tool call. Run the complete quality gate from a clean checkout when a runtime environment is available.

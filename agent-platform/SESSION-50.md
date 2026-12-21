# Session 50 — Close MCP approval TOCTOU window

Date: 2026-12-21

## Repository inspection

Inspected the current `MCPInvocationGate`, `CatalogCache`, approval store and invocation regression suite. The existing invocation path already derived risk and policy fingerprints from the catalog and required a durable write-intent audit before consuming an approval. However, it awaited that audit after validating arguments and before computing the fingerprint passed to approval consumption.

That introduced a time-of-check/time-of-use window: if tool rediscovery or operator policy changed the catalog during the audit await, old validated arguments and old risk could be paired with a newly computed fingerprint. An approval issued against the old catalog could therefore be consumed under the new fingerprint.

## Shipped vertical slice

Updated `agent_platform/mcp/invocation.py`:

1. Capture the catalog fingerprint before any asynchronous write-audit operation.
2. Preserve the original validated arguments and risk classification.
3. After the mandatory audit await, re-fetch the tool and compare the current fingerprint and risk against the snapshot.
4. Revalidate the original arguments against the current schema.
5. Consume approval using the original fingerprint only after all checks pass.
6. Fail closed and emit an approval-denied event if catalog state changed.

Added `test_catalog_change_during_async_audit_cannot_reuse_approval` to `tests/test_mcp_invocation.py`. Its audit callback deliberately mutates the catalog during the awaited `write_authorized` event. The expected invariant is zero calls to the MCP transport and an `approval_denied` audit outcome.

Updated `IMPLEMENTATION-MATRIX.md` with the new implementation status and remaining runtime-verification limitation.

## Design alternatives considered

1. Remove the asynchronous audit await from the authorization path — rejected because write-intent auditing must be durable before side effects.
2. Hold a catalog-wide lock across audit persistence — rejected because slow storage would block unrelated discovery and reads.
3. Snapshot the catalog policy and revalidate after the await — selected; it bounds the critical section and denies stale authorization without introducing global locking.

## Adversarial and recovery analysis

- Catalog mutation during audit: denied before approval consumption and transport invocation.
- Schema mutation that changes accepted arguments: revalidation denies.
- Risk override mutation: fingerprint and risk comparison deny.
- Audit failure: existing fail-closed behavior remains; no write is dispatched.
- Timeout after remote dispatch: existing unknown-side-effect classification and no automatic replay remain unchanged.
- Concurrent catalog mutation after the final check remains a consideration; the catalog implementation's atomic update/read semantics and transport invocation boundary should be covered by an integration test in a checked-out runtime.

## Current MCP protocol lookup

The official MCP versioning page reports `2026-07-28` as current. The latest revision makes Streamable HTTP stateless, introduces `server/discover`, uses request-scoped POST/SSE, removes protocol-level sessions and the standalone GET stream, and uses `subscriptions/listen` for change notifications. Cancellation closes the request response stream. This is a compatibility requirement, not a claim that this repository's SDK-v2 spike is production-conformant.

References:
- https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx

## Verification

Repository actions completed:
- Read current invocation source and tests before editing.
- Committed the invocation fix.
- Added the asynchronous catalog mutation regression test.
- Updated the implementation matrix.
- Session report committed after implementation.

No shell or repository checkout was available in this run. pytest, Ruff, mypy, security scans, or live MCP integration tests were not run. No pass count is claimed.

Suggested local verification:

```bash
cd agent-platform
pytest -q tests/test_mcp_invocation.py tests/test_catalog_dispatch_boundary.py tests/test_secure_dispatch.py
pytest -q tests
ruff check agent_platform tests
mypy agent_platform
```

## Benchmark impact

No general coding or Linux kernel benchmark campaign was run. This is a security correctness improvement with a deterministic regression fixture; no model score, latency, token or benchmark pass-rate improvement is claimed.

## Remaining risks

- Runtime execution of the new regression test remains pending.
- The catalog and dispatch boundary still need an actual local MCP subprocess integration test under a clean checkout.
- Durable audit storage health, authenticated browser approval inbox/CSRF, OAuth, DNS-pinned egress and current-protocol end-to-end conformance remain incomplete.
- The application UI, Docker installation, repository-aware coding workflow and VS Code extension remain incomplete.
- No official GitHub MCP server credentials or server configuration are claimed.

## Next milestone

Run the regression suite in a clean environment, then add a local MCP subprocess test that changes the tool catalog while the write-intent audit is pending and proves that the server receives no call. Continue migrating all external tool dispatch through the authenticated invocation gate.


## Read-back correction

Final source read-back caught a placement error in the first edit: the policy snapshot had initially landed in the synchronous approval-preparation method rather than the asynchronous invocation method. A follow-up commit moved the snapshot to the start of `invoke()`, before the awaited audit. The second read-back found the same anchor ambiguity had left the snapshot outside `invoke()`. The edit was corrected using a function-scoped insertion after the `async def invoke` boundary, and a fresh read-back confirmed the snapshot is now captured inside `invoke()` before the awaited audit. The final correction is commit `806a6c5ababf1743c430bc821965f3266d46b8ee`. Runtime execution remains pending.

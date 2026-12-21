# Session 51 — Bind MCP approvals to the exact preparation snapshot

Date: 2026-12-21

## Repository inspection

Inspected the latest repository commits and read back the MCP invocation gate, its regression tests, and the implementation matrix. The preceding session fixed catalog mutation during the asynchronous write-intent audit in `invoke()`.

A second, earlier authorization boundary remained inconsistent: `prepare()` captured `policy_hash`, validated the tool and arguments, but then passed a freshly recomputed catalog fingerprint to approval persistence instead of the captured value. Under concurrent catalog refresh from another thread, the ticket could silently bind to a policy different from the one whose arguments and risk were checked.

## Shipped change

In `agent_platform/mcp/invocation.py`, approval preparation now passes the already captured `policy_hash` to `SQLiteApprovalStore.issue()`. The approval ticket therefore records the exact fingerprint associated with the validation and grant decision.

Added `test_prepare_binds_approval_to_snapshot_before_store_callback` to `tests/test_mcp_invocation.py`. It wraps approval persistence with a catalog mutation, simulating a concurrent refresh between policy snapshot and ticket issuance. The expected result is that the ticket remains bound to the original snapshot; the subsequent invocation rejects it as stale and the transport receives zero calls.

Updated `IMPLEMENTATION-MATRIX.md` to record both preparation-time and invocation-time race regression coverage.

## Design alternatives

1. Recompute the fingerprint immediately before ticket persistence — rejected; it repeats the defect by binding the approval to policy not used for validation.
2. Hold a catalog-wide lock around validation and SQLite persistence — rejected for now; it would couple catalog refresh latency to storage latency.
3. Capture the immutable fingerprint once and pass it through approval issuance and invocation — selected; it preserves the authorization decision's identity and fails closed on later catalog changes.

## Adversarial and recovery analysis

- Catalog update during preparation: ticket binds to the original fingerprint; invocation rejects it as stale.
- Catalog update during awaited write audit: prior session's post-await revalidation rejects it before dispatch.
- Approval replay: SQLite single-use semantics remain unchanged.
- Audit sink failure: writes remain fail-closed.
- Remote timeout/cancellation: side-effect status remains unknown and the consumed approval is not replayed.
- Remaining concurrency concern: the catalog cache is not explicitly synchronized across arbitrary threads. The regression exercises an interleaving at the persistence callback, but a dedicated catalog lock/atomic snapshot API and a checked-out threaded integration test remain future hardening.

## Current MCP public specification lookup

Searched current official MCP sources on 2026-12-21. The latest stable specification surfaced is `2026-07-28`, published 2026-07-28. It makes Streamable HTTP stateless, removes the old session handshake and standalone GET stream, adds `server/discover`, requires request-scoped POST/SSE handling and method/name headers, introduces `subscriptions/listen`, and moves Tasks to an extension. OAuth hardening includes authorization-server issuer validation and migration away from Dynamic Client Registration toward Client ID Metadata Documents.

References:
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- https://blog.modelcontextprotocol.io/posts/2026-07-28/

This is a compatibility review only. The product's SDK-v2 stateless adapter remains experimental and is not represented as fully conformant.

## Verification

Commands actually run: none. GitHub connector operations were used to inspect, edit, commit and read back repository files. No local shell, pytest, Ruff, mypy, dependency audit, secret scan, or MCP subprocess runtime was available. No test pass count is claimed.

Suggested verification from a clean checkout:

```bash
cd agent-platform
pytest -q tests/test_mcp_invocation.py
pytest -q tests/test_catalog_dispatch_boundary.py tests/test_secure_dispatch.py
pytest -q tests
ruff check agent_platform tests
mypy agent_platform
```

## Benchmark impact

No general coding benchmark or Linux kernel/driver benchmark was executed. This is a security correctness fix with a deterministic regression fixture; no model score, token efficiency, latency or benchmark pass-rate improvement is claimed.

## Remaining risks

- Both race regression tests are committed but await runtime execution.
- CatalogCache does not yet provide a thread-safe atomic snapshot/compare-and-consume operation across independent OS threads.
- Current MCP SDK-v2 adapter, OAuth, authenticated approval UI/CSRF, durable audit semantics, and remote egress deployment remain incomplete or experimental as recorded in the matrix.
- Runnable web UI, Docker install, complete repository-aware coding workflow and VS Code extension remain incomplete.
- No official GitHub MCP server credentials or configuration are claimed.

## Next milestone

Add an atomic catalog snapshot/guard abstraction (or explicitly constrain catalog mutation to one serialized owner), then run both race tests and the full focused MCP security suite in a clean checkout. Next continue the model/provider contract probes and a runnable coding workflow without treating benchmark scaffolding as the product.

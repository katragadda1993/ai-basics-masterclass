# Session 44 — MCP approval identity regression coverage

Date: 2026-12-21

## Repository inspection

- Confirmed the latest main-branch commit was `afde74c1a23c5f533133733e818c63841fd52a53` (Session 43 report).
- Re-read `agent_platform/mcp/approval_store.py` and the implementation matrix before choosing this slice.
- The durable store already binds tickets to operator, server, tool, canonical argument digest, expiry, single-use state and a policy fingerprint. The existing matrix did not yet show focused regression coverage for every binding dimension.

## Shipped artifact

Added `tests/test_mcp_approval_binding_regressions.py` with three focused tests:

1. A ticket cannot be consumed by a different operator, server, tool, argument payload or policy fingerprint. The policy fingerprint is the existing explicit binding for a changed risk policy.
2. A ticket is single-use and expires.
3. A different operator cannot approve the pending ticket.

Updated `IMPLEMENTATION-MATRIX.md` to record the coverage and keep runtime verification explicitly pending.

Commit sequence:
- Test: `ae7c96cf23955f280ea31e2f8103c4c546666290`
- Matrix: `47481863d69e541687008e0a5a1e385374c06494`

## Design alternatives

1. Add a separate risk column to the database immediately — deferred because the existing policy fingerprint already binds the complete reviewed policy; changing schema/API without inspecting every dispatcher call site would add migration risk.
2. Trust the existing tests and add no regression coverage — rejected because the critical binding invariants should be explicit and independently testable.
3. Add focused store-level tests for each ticket binding dimension — selected; small, credential-free and directly exercises the durable boundary.

## Verification

- Read the current approval-store implementation from GitHub.
- Committed the new regression test file and implementation-matrix update.
- Runtime pytest, lint, type checking and integration tests were not run: no checked-out repository runtime is available in this connector-only session.
- No pass count is claimed. No MCP tool was invoked and no external side effect was performed.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_mcp_approval_binding_regressions.py
pytest -q tests
ruff check agent_platform tests
mypy agent_platform
```

## Current MCP specification review

The official MCP `2026-07-28` specification is now published. Relevant Streamable HTTP changes include removal of protocol-level sessions, request-scoped POST/SSE responses, required protocol/method headers, stateless discovery, cache hints on list results, and request-stream closure as cancellation. See:
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx

The repository's matrix still correctly marks the SDK v2 path as experimental and does not claim complete 2026-07-28 conformance.

## Benchmark impact

No benchmark was executed. This adds security regression coverage for authorization-ticket reuse; it does not establish a measured model or coding-agent success-rate improvement.

## Remaining risks

- Regression tests need execution in a clean checkout.
- The browser-facing approval inbox and CSRF protection remain planned.
- The 2026-07-28 SDK v2 adapter is not yet integrated into the production registry.
- The web UI, Docker deployment, repository-aware coding workflow and VS Code extension remain incomplete.

## Next milestone

Execute the MCP acceptance suite in a clean local environment, then add an end-to-end dispatch test proving that a changed catalog/tool risk policy invalidates a pending approval before any remote tool invocation. Keep all writes behind the approval store and never automatically retry a write with an uncertain remote outcome.

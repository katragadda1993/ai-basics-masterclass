# Session 63 — Durable approval decision audit

Date: 2026-12-22

## Repository inspection and selected blocker

Inspected the latest `agent-platform/` tree, the previous session report, the MCP approval store, and the existing inbox regression suite. The inbox already had operator-scoped keyset pagination and did not expose arguments. The remaining gap was that approve/reject decisions changed durable state without leaving a durable, queryable decision history.

## Shipped vertical slice

- Added an additive SQLite `approval_events` table and operator/event index.
- Approval and rejection decisions now append an audit event in the same SQLite transaction as the state transition.
- Audit events record ticket, operator, server, tool, decision and timestamp; they never include arguments or argument hashes.
- Added bounded, operator-scoped, descending event pagination with validation of limits and cursors.
- Reopening the SQLite store preserves the audit history.

## Design alternatives considered

1. Keep logs only: rejected because logs can be rotated, redacted or lost independently of the approval state.
2. Write audit events asynchronously: rejected because a crash could persist a decision without its audit record.
3. Insert event in the same SQLite transaction as the decision: selected; state and evidence commit or roll back together.

The design assumes operator_id is supplied by a trusted authenticated application layer. This core store does not authenticate a browser or session and must not be exposed directly as an HTTP endpoint.

## Changed paths

- `agent-platform/agent_platform/mcp/approval_store.py`
- `agent-platform/tests/test_mcp_approval_inbox.py`

## Commits

- Implementation: `e130bdcd0ffaec597f484efbd39c50e09a1dbb5e`
- Tests: `d53baba1615188c31e8aa5f995b1be48c4fd0723`

Both files were fetched from GitHub after the writes; the implementation includes the audit table, transactional inserts and query method, and the test file includes the two new audit regression tests.

## Quality gate and verification

- GitHub API writes: successful.
- GitHub source/test read-back: successful.
- Python pytest, Ruff and mypy: not run; this session had GitHub repository access but no checked-out Python execution environment.
- Docker/API smoke tests: not run.
- Runtime pass/fail counts: unavailable; no tests are claimed as executed.

## Failure and security analysis

- A failed audit insert occurs inside the decision transaction and therefore prevents a partial decision commit.
- Repeated decisions do not create duplicate audit rows because only a pending ticket can transition.
- Event queries filter by operator and omit user-supplied tool arguments.
- Audit rows are append-only through this API, but database administrators can still modify SQLite files; tamper-evident chaining/signatures are not implemented.
- The application authentication, CSRF, session-to-operator mapping, and UI remain unimplemented.

## Benchmark impact

No general coding or Linux kernel benchmark was run. No token, latency, task-success or model-quality gain is claimed. This change improves auditability and restart evidence for approval decisions; performance should be measured locally with representative approval volumes.

## Next milestone

Implement the session-authenticated approval HTTP surface and user-facing inbox only after selecting and documenting the web framework already used by the runnable application. Identity must come from verified session state, never request JSON. Add CSRF protection, exact action scope, denial behavior, rate limits and integration tests. Keep approval/decision writes behind explicit human action.

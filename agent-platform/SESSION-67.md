# Session 67 — Read-only grant revocation regression

Date: 2026-12-27

## Inspected first
- Re-read current main branch metadata, Session 66, README, package metadata, MCP invocation gate, authenticated approval store, approval API, and grant-revocation tests.
- Confirmed the latest product work already includes the model capability probe, provider contract tests, diagnostic trace schema, approval inbox, authenticated host-issued sessions, and a durable MCP invocation gate.
- Confirmed the latest documented blocker: complete race coverage for the grant boundary before expanding application workflows.

## Shipped
- Added a focused read-only regression to `tests/test_mcp_grant_revocation.py`.
- The test revokes a read grant inside lazy connection lookup, after preflight authorization but before the coroutine scheduled by `asyncio.wait_for` enters the transport.
- It asserts the call fails closed, the transport receives zero calls, and the audit records exactly one denial.
- This complements the existing write-path race tests and prevents read operations from becoming a weaker authorization path.

## Design alternatives considered
1. Rely only on preflight authorization: rejected because lazy connection startup can yield or mutate grant state.
2. Recheck only after connection resolution: chosen because the invocation gate already performs a final check inside the scheduled dispatch coroutine; regression coverage now verifies the read path too.
3. Hold a grant-store lock across remote transport execution: rejected because it couples authorization storage to network latency and risks lock starvation. A future revocation generation/token can provide stronger linearization if concurrent grant updates become a measured issue.

## Changed paths
- `agent-platform/tests/test_mcp_grant_revocation.py`

## Commit
- `9d44c47accf115eeed080cd6f05f5fb9e705a75c`

## Verification
- GitHub source update: succeeded.
- GitHub read-back: succeeded; both the test source and session record were fetched after the writes.
- Local pytest/Ruff/mypy/Docker runtime: not available through the connected repository interface; not run and no pass count claimed.
- No hosted CI added.

## Security review
- The test exercises a confused-deputy timing window: user grant changes during transport resolution.
- Tool descriptions and remote outputs remain untrusted; the invocation gate enforces grants outside the model.
- Read-only classification remains operator-owned, never inferred from MCP annotations.
- Cancellation after dispatch still has an inherently ambiguous remote side-effect outcome; audit records must preserve that uncertainty.
- Current public assurance guidance emphasizes tool inventory, least privilege, external authorization and approval gates; MCP itself does not confer trust or authorization.

## Benchmark impact
No model, coding-agent or Linux kernel benchmark was run. No success-rate, latency, or token-efficiency improvement is claimed. The change adds a negative security regression case only.

## Next milestone
Wire approval decision records from the authenticated approval API to the exact ticket store consumed by the invocation gate, then run the full local MCP security suite. Continue model/provider protocol tests after the approval lifecycle is end-to-end. Preserve local-first behavior, folder boundaries, and no-hosted-CI policy.

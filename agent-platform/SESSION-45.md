# Session 45 — Fail-closed MCP approval policy binding

Date: 2026-12-21

## Repository inspection

- Inspected the latest commits and re-read the Session 44 report, implementation matrix, approval store, and approval regression tests.
- The prior slice covered operator/server/tool/argument/policy mismatch after a ticket was issued, but the store still accepted a missing policy fingerprint when minting a ticket. That allowed an unbound ticket to exist and made a missing fingerprint at consumption a dangerous API misuse case.

## Shipped change

Updated agent_platform/mcp/approval_store.py:

- Ticket issuance now requires a non-empty policy fingerprint.
- Ticket issuance rejects blank operator, server, and tool identities.
- Ticket consumption fails closed if the policy fingerprint is absent or blank, before database access.
- Existing policy-hash equality remains enforced in the atomic consume transaction.

Added regression cases to tests/test_mcp_approval_binding_regressions.py:

- Missing policy fingerprint cannot mint a ticket.
- Missing policy fingerprint cannot consume a valid approved ticket.
- Correct policy fingerprint can still consume the ticket.
- Blank operator, server, and tool identities cannot mint tickets.

Updated IMPLEMENTATION-MATRIX.md to record implementation status while leaving runtime verification pending.

## Design alternatives

1. Treat a missing policy hash as a stable default — rejected; this silently converts a policy omission into a reusable approval scope.
2. Keep it optional and rely on dispatcher discipline — rejected; callers can omit it accidentally and the store is the security boundary.
3. Require a non-empty fingerprint at mint and consume — selected; fail-closed with no schema migration. Existing unbound legacy rows become unusable through this API and must be re-approved under an explicit policy.

## Security / failure analysis

- Policy changes invalidate old tickets through the existing fingerprint comparison.
- Replays remain prevented by the atomic single-use state transition.
- Missing identity/policy data cannot create a permissive ticket.
- A remote write with an uncertain outcome must still not be retried automatically; this change does not alter that rule.
- Prompt injection and tool-output trust are unaffected; dispatcher-level authorization and end-to-end no-invocation-before-approval remain the next security milestone.

## Verification

- GitHub repository inspected before editing.
- Changes committed through the GitHub connector.
- Updated source and tests are scheduled for read-back verification.
- No checked-out runtime is available in this session. pytest, Ruff, mypy, and MCP integration tests were not run. No pass count is claimed.
- No GitHub MCP credentials were configured and no external tool side effect was performed.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_mcp_approval_binding_regressions.py
pytest -q tests
ruff check agent_platform tests
mypy agent_platform
```

## Benchmark impact

No model or coding-agent benchmark was executed. This is a security-boundary hardening change and does not establish a measured task-success improvement.

## Remaining risks

- Runtime verification remains outstanding.
- End-to-end dispatcher test must prove policy/catalog changes block remote invocation before network I/O.
- Existing approval API callers must be checked for a policy fingerprint; callers omitting it now fail closed.
- SDK v2 integration, web approval inbox/CSRF, complete MCP lifecycle, app UI, Docker packaging, coding workflow, and VS Code extension remain incomplete.

## Next milestone

Add an end-to-end dispatch regression using a counting mock MCP server: issue approval, mutate the catalog/risk policy, attempt dispatch, and assert the remote invocation count remains zero. Then execute the focused tests in a clean checkout and record actual results.

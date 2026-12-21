# Session 47 — Bind dispatch approvals to current policy fingerprints

Date: 2026-12-21

## Repository inspection

- Inspected the latest MCP implementation and Session 46 report.
- Followed the approval path through AuthenticatedApprovalStore and secure_dispatch.
- Found a material gap: the older SQLiteApprovalStore already bound approvals to policy hashes, but the authenticated dispatch store used by the unified dispatcher bound tickets only to operator, server, tool and arguments. A policy/catalog change could therefore leave an approval valid if the action payload stayed the same.

## Shipped vertical slice

Updated agent_platform/mcp/authenticated_approval.py:
- Added a policy_hash column to newly created approval tables.
- Added an additive migration for existing SQLite databases.
- New tickets require a non-empty policy fingerprint.
- Ticket consumption compares the stored fingerprint to the current trusted fingerprint.
- Legacy tickets without a fingerprint fail closed.
- Raw approval tokens remain hashed at rest.

Updated agent_platform/mcp/secure_dispatch.py:
- Added a policy fingerprint argument supplied by the trusted caller.
- Write and consequential actions reject missing fingerprints.
- The current fingerprint is checked by the approval store before the invoke callback can run.
- Read-only calls retain their existing explicit-grant behavior.

Updated tests:
- tests/test_authenticated_approval.py covers persistence, mismatched policy, expiry, single-use, restart, token hashing, invalid TTL and concurrent consumers.
- tests/test_secure_dispatch.py adds a counting-invoker test proving a policy change and missing fingerprint both deny before invocation.

## Design alternatives considered

1. Invalidate all approvals on every policy change. Simple but unnecessarily discards approvals for unrelated tools.
2. Bind approval only to the argument digest. Rejected because identical arguments can have different risk or permission meaning after a catalog/policy update.
3. Bind the one-time ticket to the trusted policy fingerprint and verify at dispatch. Selected; the approval is specific to the current action and authorization policy, and a changed fingerprint fails closed.

## Security and recovery analysis

- The model cannot choose the policy fingerprint; the trusted dispatch caller supplies it.
- A stale approval cannot authorize a changed policy.
- The policy comparison occurs before invoking the remote tool.
- The ticket remains single-use and operator/server/tool/argument bound.
- The schema migration is additive. Existing unbound tickets are deliberately unusable after upgrade rather than being silently upgraded to trusted approvals.
- A remote write that times out after dispatch remains an ambiguous outcome; automatic retry is still unsafe and is not introduced here.

## Verification

Repository changes were committed through the connected GitHub repository integration.

Runtime verification was not available in this connector-only environment:
- pytest: not run
- Ruff: not run
- mypy: not run
- end-to-end MCP server tests: not run

No pass count is claimed.

Run from a checkout:

```bash
cd agent-platform
pytest -q tests/test_authenticated_approval.py tests/test_secure_dispatch.py
pytest -q tests
ruff check agent_platform tests
mypy agent_platform
```

## Benchmark impact

No model or coding-agent benchmark was run. This change strengthens the security boundary and has no measured impact on task success, latency or token cost.

## Remaining risks

- All external call sites that issue authenticated approval tickets must pass the current policy fingerprint. The focused tests were updated; a full runtime suite is still required to detect other call sites.
- The browser-facing approval inbox and CSRF protection are not implemented.
- The stateless MCP adapter remains experimental and not integrated into the production registry.
- No real GitHub MCP credentials or server have been configured.

## Next milestone

Inspect all approval issuance call sites and run the full quality gate in a clean checkout. Then connect the approval gate to a local counting MCP fixture and verify catalog/policy invalidation prevents remote invocation.
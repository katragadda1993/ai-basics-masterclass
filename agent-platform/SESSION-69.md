# Session 69 — Cross-operator approval isolation regression

Date: 2026-12-27

## Inspected first
- Inspected the latest repository state and prior Session 68 report.
- Re-read the MCP invocation gate, SQLite approval store, catalog cache, approval integration test, and project README.
- Confirmed approval tickets bind operator, server, tool, canonical arguments, catalog-policy fingerprint, expiry, and single-use state.
- Confirmed the package currently pins MCP Python SDK 1.30.1 and has not migrated to SDK v2.

## Shipped
Extended the approval API-to-invocation integration test with cross-operator isolation assertions:
- Mallory's pending inbox is empty for Alice's ticket.
- Mallory cannot approve Alice's ticket even when the opaque ticket ID is known.
- Mallory's approval event history remains empty.
- Alice's ticket remains pending and the existing authenticated approval flow still approves and dispatches the exact operation once.
- Existing replay-denial coverage remains in place.

This is a focused security regression test; runtime authorization behavior is unchanged.

## Design alternatives considered
1. Test only the store's operator comparison: too narrow and disconnected from the existing integration fixture.
2. Extend the shared-store API/gate integration test with an unauthorized operator attempt: selected; it tests the invariant adjacent to the real successful flow.
3. Add a new HTTP route and switch authenticated identities mid-test: deferred; it adds test harness complexity without improving this store-level invariant.

## Changed paths
- agent-platform/tests/test_approval_gate_integration.py
- agent-platform/SESSION-69.md

## Commit and read-back
- Test commit: 63b58ad8dc8e23c7a20ede0303150ceb8dd86c42
- Commit metadata fetched successfully from GitHub.
- Updated test file fetched after commit; verified both cross-operator assertions are present.
- Session report is being added as a separate documentation commit.

## Verification actually performed
- GitHub update-file operation: succeeded.
- GitHub read-back: succeeded.
- GitHub commit metadata lookup: succeeded.
- Local pytest, Ruff, mypy, Docker, security scanners, and benchmark harness: not run; this environment has repository connector access but no local checkout execution.
- No test pass count is claimed. Run locally: cd agent-platform && pytest -q tests/test_approval_gate_integration.py

## Current MCP SDK compatibility finding
Checked the official MCP Python SDK release page on 2026-12-27:
- SDK v2.4.1 was released 2026-12-21.
- v2 is the current stable SDK line and supports the 2026-07-28 protocol revision while retaining compatibility with earlier client revisions.
- SDK v1 is maintenance-only; this repository still pins v1.30.1.
- v2 changes client/protocol behavior, including discovery-first negotiation and stateless request semantics for the 2026-07-28 revision. A blind dependency bump is unsafe.

Decision: keep the existing v1 pin for this run. The next migration should be isolated behind adapter contract tests covering old-server fallback, stdio, Streamable HTTP, same-origin redirects, OAuth, cancellation, and tool-result association before changing dependencies.

Official references:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/
- https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/whats-new.md

## Security/recovery review
- Cross-operator assertions protect against ticket-ID disclosure becoming cross-operator authority.
- A guessed or leaked ticket identifier is insufficient to approve it.
- External write execution still requires exact approval and independent grant/schema/audit checks.
- Timeouts or disconnects after dispatch can leave side-effect status unknown; automatic replay remains unsafe.
- No real GitHub write was executed and no GitHub MCP credentials were configured.

## Benchmark impact
No coding-agent or Linux kernel benchmark was run. This adds one cross-operator authorization regression check; no model quality, latency, token efficiency, or task-success improvement is claimed.

## Status and next milestone
The product remains an early security-core implementation, not a complete installable application. Next:
1. Run the existing MCP security tests in a local checkout and fix failures.
2. Add a local mock MCP server acceptance path and lifecycle/reconnect tests.
3. Add SDK v2 adapter contract tests before migrating from v1.
4. Continue authenticated server settings/lifecycle and per-tool grants.

Preserve the standalone agent-platform boundary, local-only default, no-hosted-CI policy, and existing automation configuration.

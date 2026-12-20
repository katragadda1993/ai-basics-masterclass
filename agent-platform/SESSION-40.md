# Session 40 — ambiguous MCP write outcomes

Date: 2026-12-20

## Repository inspection

Inspected the latest main-branch implementation matrix, MCP SDK v2 probe,
invocation gate, its security tests, README and prior session record. The SDK v2
catalog fingerprint hardening from the previous session is present. The highest
value adjacent issue was write outcome ambiguity after dispatch.

## Shipped change

- agent_platform/mcp/invocation.py: audit events now carry
  side_effect_status. Successful writes are marked completed; write calls
  that time out, are cancelled, or raise after dispatch are marked unknown.
  Read calls use not_applicable.
- tests/test_mcp_invocation.py: the timeout regression now exercises an
  approved write, verifies timeout cancellation and the unknown-outcome audit
  field, and confirms that the consumed approval cannot be replayed.
- docs/MCP_WRITE_OUTCOME_SEMANTICS.md: documents why a timeout is not proof
  of remote failure and why automatic write retries are unsafe.
- IMPLEMENTATION-MATRIX.md: records the capability as implemented, with
  runtime execution still pending.

## Alternatives considered

1. Retry on timeout: rejected because the remote server may have completed the
   operation before the response was lost, producing duplicate side effects.
2. Return a generic failure: rejected because it incorrectly implies that the
   operation did not happen.
3. Record an explicit unknown side-effect state and require operator inspection
   before a fresh approval: selected. This is conservative and auditable.

## Verification

GitHub writes succeeded and all changed files were read back. Python tests,
Ruff, mypy, dependency checks and live MCP tests were not run because this
connector session does not provide a local Python execution environment.
Focused local command:

    cd agent-platform
    pytest -q tests/test_mcp_invocation.py

No test pass count is claimed. No commit was created locally; GitHub file
updates created the commits. No hosted CI was added.

## Risk and benchmark impact

A timeout remains an ambiguous remote outcome; the audit field makes that
uncertainty explicit but does not provide distributed exactly-once execution.
An operator must inspect the remote system before issuing a newly approved
attempt. No general coding or Linux kernel benchmark was run and no token,
latency or success-rate improvement is claimed.

## Current protocol compatibility

The official MCP 2026-07-28 specification describes stateless Streamable HTTP,
server/discover, request metadata and request-scoped JSON/SSE responses. Its
Streamable HTTP transport requires POST and JSON/SSE response handling; local
servers should bind to loopback and remote servers should authenticate. Sources:
- https://modelcontextprotocol.io/specification/2026-07-28/basic
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- https://blog.modelcontextprotocol.io/posts/2026-07-28/

The repository's SDK v2 probe remains experimental and is not a production
integration. The existing SDK v1 adapter remains separate.

## Next milestone

Run the MCP invocation and SDK v2 regression suites in a clean local checkout,
then add the credential-free SDK v2 mock-server acceptance harness. Continue
provider protocol contract tests and the repository-aware coding workflow.

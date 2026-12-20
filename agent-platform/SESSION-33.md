# Development session 33 — MCP protocol compatibility review

## Shipped

Added `docs/MCP_PROTOCOL_COMPATIBILITY.md` and updated the implementation matrix to make protocol-generation boundaries explicit.

The review found three materially different states in the current tree:
- The pinned official Python SDK v1 adapter declares and uses MCP `2025-11-25` stateful initialize/session behavior.
- The separate HTTPX stateless adapter targets MCP `2026-07-28`, but remains experimental and incomplete.
- The official Python SDK v2 client API is not integrated.

The document records the actual differences, migration alternatives, required regression gates and a security warning: hostname allowlisting without connection-time DNS pinning or an enforced egress boundary does not prevent DNS rebinding.

## Alternatives considered

1. Upgrade the entire host to SDK v2 immediately — rejected for this small session because the v2 transport/API/dependency changes have broad regression risk.
2. Keep only SDK v1 — rejected as a long-term direction because it cannot represent the current stateless Streamable HTTP protocol.
3. Preserve an explicitly labelled dual-track transition and migrate in a focused follow-up — selected. The status matrix now prevents either adapter from being misrepresented as complete current-spec support.

## Changed paths

- `agent-platform/docs/MCP_PROTOCOL_COMPATIBILITY.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`

## Commits

- `e3b7325c0ddecf7020bde1a702bec6cc3e7d3a76` — compatibility and migration document
- `1aac421dd95705cb7a0af4233d39551a3e7e13e4` — implementation matrix update

## Verification

- Inspected current GitHub repository metadata and the latest package/MCP source tree.
- Read back the compatibility document and implementation matrix after commits.
- No Python runtime or local checkout is exposed by the connected GitHub environment. Pytest, Ruff, mypy, package installation, local MCP fixtures and live interoperability tests were not run. No test pass count is claimed.

## Benchmark impact

No benchmark tasks or scoring criteria changed. No model/provider benchmark result is claimed. This work improves benchmark integrity by making protocol version and SDK generation explicit in future run metadata.

## Remaining risks

- SDK-v2 migration and its `httpx2` dependency are outstanding.
- DNS pinning / enforced remote egress controls are outstanding for both legacy and stateless HTTP paths.
- The stateless adapter still lacks full discovery negotiation, subscriptions, resource/prompt lifecycle and OAuth integration.
- MCP GitHub interoperability acceptance tests and the user-facing product remain incomplete.

## Next concrete milestone

Implement a policy-enforced remote HTTP transport with connection-time DNS validation/pinning (or a documented egress-proxy contract), plus regression tests for rebinding, redirects and credential non-disclosure. Then plan the SDK-v2 migration as a separate vertical slice.

No hosted CI added. Existing curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

# Session 85 — MCP SDK v2 Streamable HTTP vertical slice

## Delivered

- Added `agent_platform/mcp/sdk_v2_http.py`, an isolated SDK v2 Streamable HTTP adapter.
- Added fake-client tests for discovery/invocation, endpoint allowlisting, credential-bearing URL rejection, repeated pagination cursor rejection, and use-after-close.
- Documented the adapter and its limitations in the product README.

## Security and design

The adapter uses the SDK's `Client(endpoint)` entry point and leaves protocol negotiation to the SDK. It bounds timeouts, page count, tool count, and JSON argument size. It requires an explicit hostname allowlist and rejects endpoint userinfo, query strings, and fragments. It is deliberately not wired into the default registry: remote server tool descriptions and outputs remain untrusted, and the host-owned invocation gate must perform schema validation, grants, approval and audit before any tool call.

Alternatives considered:
1. Direct HTTP/protocol implementation — rejected because it duplicates SDK negotiation and transport logic.
2. Immediate registry migration — rejected because existing default dependencies and security integration gates are not yet verified against SDK v2.
3. Isolated SDK v2 adapter with explicit host allowlist — selected as the smallest reviewable vertical slice.

## Verification

- GitHub file read-back: passed for adapter, test and README.
- Branch comparison against `main`: 16 commits ahead, 0 behind at verification.
- Runtime pytest, Ruff, mypy, dependency scan and HTTP wire-level smoke test: not run in this connector environment.

## Remaining risks

- Fake-client tests do not establish real Streamable HTTP compatibility.
- DNS rebinding and post-validation address changes require process/container egress enforcement.
- OAuth, reconnect semantics, cancellation over a real remote connection and secure credential storage remain unverified.
- The adapter is not part of the default registry.

## Next milestone

Run the new test suite in a local SDK v2 environment, then add a real local Streamable HTTP fixture and exercise discovery, timeout, cancellation, reconnect and host-side approval denial before registry integration.

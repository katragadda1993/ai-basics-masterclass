# Session 79 — MCP v2 adapter negative-contract guards

Date: 2026-12-30

## Repository inspection
Inspected the latest main-branch handoff (Session 78), the SDK v2 compatibility adapter, the official-SDK in-process contract test, package constraints, and current MCP test layout. Production remains pinned to MCP Python SDK 1.30.1; this session did not change runtime dependencies or enable v2 in production.

## Public SDK check
The official Python SDK release page reports v2.4.1, published 2026-12-21. The official v2 documentation specifies Python 3.11+, stdio and Streamable HTTP support, and a first-class client API. SDK v2 is a breaking transition from the existing v1 production dependency. Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/get-started/installation.md
- https://py.sdk.modelcontextprotocol.io/

## Shipped artifact
Added `tests/test_mcp_sdk_v2_contract_guards.py` with negative and edge-case tests for the isolated SDK v2 adapter:
- Shared acyclic references remain accepted (cycle detection must not reject valid shared subtrees).
- NaN and infinities are rejected before JSON serialization.
- Non-string object keys, cyclic structures, and unsupported Python objects are rejected.
- Invalid timeout and pagination-limit values are rejected.
- Repeated pagination cursors, malformed page payloads, and page-limit exhaustion fail closed.

Commit: `293e1225fe9be4bb9a445cbee4d4a221d9c182dc`

## Design alternatives
1. Move production to SDK v2 now — rejected because transport/auth/lifecycle and full approval integration are not yet verified.
2. Rely only on the existing happy-path real-SDK test — rejected because it misses malformed model-controlled input and pagination failure cases.
3. Add isolated negative-contract tests without changing production dependency resolution — selected; this improves the safety boundary while preserving the current v1 runtime.

## Verification
- Repository and Session 78 inspection: completed.
- Official SDK public release/docs lookup: completed.
- GitHub file creation: succeeded and returned the commit above.
- Runtime tests, formatting, lint, type checks, dependency audit, and clean-install test: not run; this connector session has no Python execution environment.
- No test pass count is claimed. The new test file is committed but runtime verification is pending.

## Risks and benchmark impact
- SDK v2 is not enabled in production.
- These tests exercise the adapter's validation/pagination logic with fake clients; the existing separate in-process test remains the real SDK interoperability check.
- No general coding benchmark or pinned Linux kernel benchmark result changed.
- A transport timeout after a remote write can still leave an unknown outcome; writes must not be automatically retried without an idempotency contract.

## Next milestone
Run the v2 in-process and adapter negative tests in a clean Python 3.11+ environment with MCP SDK 2.4.1, then add a real stdio subprocess v2 contract behind the existing executable allowlist and external approval gate. Keep production on v1 until reconnect, cancellation, OAuth, and approval acceptance tests pass.

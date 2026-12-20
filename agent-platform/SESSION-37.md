# Session 37 — Validate both MCP tool schema directions

**Date:** 2026-12-20

## Delivered

Extended the isolated MCP Python SDK v2 read-only discovery probe to validate both advertised input schemas and output schemas (when supplied) against JSON Schema Draft 2020-12.

The validation helper emits only the tool name, schema direction (input or output) and stable exception class. It never echoes schema contents or exception messages. Tools without an output schema remain valid.

## Changed paths

- agent-platform/experiments/mcp-sdk-v2/probe.py
- agent-platform/experiments/mcp-sdk-v2/tests/test_probe.py
- agent-platform/experiments/mcp-sdk-v2/README.md
- agent-platform/IMPLEMENTATION-MATRIX.md

## Commits

- Probe helper and output-schema validation: 3defe139a1caf289e7bce67fc4a29e6ee8e0f3e9
- Extract reusable validation helper: 15e53375f9b633282e249f44aca99cc7be8a8a65
- Regression tests: dbb09af12dc64902a807549bdc72f09e85fb1824
- Documentation: f0f33a91f995c02210abc6fb967e850f5048731c
- Implementation matrix: e67817190c6baef699e06261f54c15a9246505ea

## Alternatives and security reasoning

1. Validate only input schemas — rejected because advertised output contracts can also be malformed.
2. Echo JSON Schema validation errors — rejected because diagnostics may expose schema content or attacker-controlled strings.
3. Report stable schema direction and exception class only — selected to support debugging without reflecting untrusted schema payloads.

A malformed schema is discovery metadata, not permission to invoke a tool. This probe remains read-only and is not a production authorization boundary.

## Verification

- GitHub writes: successful.
- GitHub source read-back: pending final check in this run.
- Runtime pytest: not run; no local repository execution environment is exposed by the connector.
- Ruff/mypy/uv lock: not run.
- MCP server negotiation, timeout and reconnect integration: not run.
- No automated pass count is claimed.

## Remaining risks

The SDK v2 probe remains isolated and experimental. Production MCP dispatch still requires the production grant, approval, audit and egress controls. The SDK v2 transitive lockfile and local mock-server interoperability suite remain outstanding. No GitHub MCP credentials or server are configured by this change.

## Benchmark impact

No coding benchmark ran. No model quality, latency, token or success-rate improvement is claimed.

## Next milestone

Run the isolated test suite and generate its reproducible lockfile in a real checkout; then add local mock-server protocol negotiation and malformed-catalog integration tests before considering production dual-stack routing.

No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.
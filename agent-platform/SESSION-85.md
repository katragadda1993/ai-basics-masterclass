# Session 85 — bounded MCP tool-result validation

Date: 2027-01-02

## Repository inspection

Re-read the latest Session 84 report, MCP dispatch implementation, catalog, project README, implementation matrix and status history. The previous work protects tool invocation against a catalog refresh between approval and dispatch. The next uncovered boundary was the response path: tool output is untrusted and needs an explicit host-side size/shape policy before prompt assembly.

## Shipped artifact

- `agent-platform/agent_platform/mcp/result_validation.py`
  - Requires a result object and a content array.
  - Validates text/media/resource/resource-link block shapes.
  - Validates `isError`, `structuredContent` and `_meta`.
  - Rejects non-JSON values and non-finite JSON numbers.
  - Enforces a configurable UTF-8 serialized byte ceiling (default 1 MiB).
  - Returns a detached JSON copy.
  - Provides an explicit `untrusted_tool_context` wrapper with `instructions_allowed=False`; text is data, not instructions.
- `agent-platform/tests/test_mcp_result_validation.py`
  - Covers valid detached results, untrusted labeling, malformed envelopes/blocks, invalid flags, unsupported block types, non-JSON values, oversize output and invalid limits.
- `agent-platform/IMPLEMENTATION-MATRIX.md`
- `agent-platform/STATUS.md`

## Design alternatives

1. Rely on SDK parsing only — rejected because it does not define the host's aggregate output byte budget or prompt-context trust label.
2. Enforce MCP response shape in the shared native/MCP dispatcher — rejected because native tools do not return MCP envelopes.
3. Validate at an MCP-specific response boundary before model-context assembly — selected.

Important limitation: the new validator is currently a standalone module and is **not yet wired into the live SDK invocation path**. The feature is implemented as a reusable component, not end-to-end output enforcement. The next milestone must wire it into the v1 and v2 adapters and verify conversion of SDK result objects.

## Current public protocol check

- Official MCP protocol revision `2026-07-28` is the current published specification. It describes stateless requests, cacheable/paginated list results, discovery and the revised authorization model.
- Official Python SDK v2.4.1 is the current stable release listed, published 2026-12-21. SDK v2 is the stable line for the 2026-07-28 protocol; v1 is maintenance-only.
- Project production dependency remains pinned to v1.30.1 pending migration and runtime compatibility gates. No dependency pin was changed in this session.

Sources:
- https://modelcontextprotocol.io/specification/2026-07-28
- https://modelcontextprotocol.io/specification/2026-07-28/changelog
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/get-started/installation/

## Verification

GitHub accepted the following commits:
- Source: `7eaa55f1435ce6d7e899eb93de33a3e666a306d7`
- Tests: `ee6a13d7e85d453634030854f2d3e0d7a70b023b`
- Matrix: `ebf73106601ecc16e53d8292d23c32aaced5b6f7`
- Status: `5f0fc1b6df7b4f97aba80ed6716b132f0e42e84e`

GitHub read-back is the available verification method. No local Python checkout/runtime is exposed in this connector session. pytest, Ruff, mypy, security/dependency scans and smoke tests were not run; no pass count is claimed. No hosted CI was added.

## Remaining risks

- Validator is not wired into the live transport response path.
- SDK v1/v2 result model conversion needs explicit tests.
- The accepted content-block type set is intentionally strict; future MCP content extensions need deliberate support.
- No actual GitHub MCP credentials/server are configured.
- Web UI, full task engine, Docker/native sandbox, VS Code extension, durable task workflow and release gates remain incomplete.

## Benchmark impact

No general coding or Linux kernel/driver benchmark was executed. No model success, regression, token, latency or cost improvement is claimed. This change adds negative-path test cases for a security boundary only.

## Next concrete milestone

Wire bounded result validation into MCP transport result normalization before prompt assembly, including advertised output-schema validation. Add a real local mock server and GitHub-shaped mock server acceptance tests for malformed/oversized output, read-only calls, denied writes, approval-gated writes, secret redaction, timeout, cancellation, disconnect/reconnect and catalog invalidation.

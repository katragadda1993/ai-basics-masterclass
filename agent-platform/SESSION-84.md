# Session 84 — MCP SDK v2 cancellation contract

Date: 2027-01-02

## Repository and prior-work inspection
Inspected the active branch `agent-platform/session-83-risk-type-guard`, the standalone product README and dependency manifest, the production MCP invocation gate, catalog validation, SDK v2 stdio adapter, and existing approval/catalog tests.

Confirmed the product remains an early security-core slice. The production dependency remains `mcp==1.30.1`; the SDK v2 stdio adapter remains isolated and is not enabled in the default registry.

## Current public SDK lookup
Checked the official MCP Python SDK release page and documentation on 2027-01-02:
- Latest listed release: v2.4.1, published 2026-12-21.
- SDK v2 is the stable line and supports MCP protocol revision 2026-07-28.
- SDK v1 is maintenance-only.
- SDK v2 exposes a first-class Client, stdio and Streamable HTTP clients, and OAuth support.
Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/get-started/installation/
- https://py.sdk.modelcontextprotocol.io/whats-new/

## Shipped artifact
Added `tests/test_mcp_sdk_v2_stdio_cancellation.py` with two focused contract tests:
1. A tool-call timeout cancels the in-flight coroutine and connection cleanup closes the client.
2. Caller cancellation propagates, is not retried/replayed, and connection cleanup closes the client.

These tests target the isolated SDK v2 adapter via injected fake client and parameter factories. They do not require credentials or a live server.

Branch: `agent-platform/session-83-risk-type-guard`
Commit: `e74c57ecacd74427819771c6ab834f1a0928382e`
File read-back was verified from GitHub after commit.

## Design alternatives considered
1. Retry a timed-out or cancelled tool call — rejected because an external write may already have occurred; retry can duplicate side effects.
2. Close the whole connection immediately on every call timeout — rejected for this narrow adapter test because transport-specific cancellation semantics should be verified separately from connection lifecycle policy.
3. Propagate cancellation and leave replay decisions to the durable task/approval layer — selected. An uncertain write must remain outcome-unknown and must never be automatically replayed.

## Verification
- GitHub repository/branch inspection: completed.
- Official SDK current-version lookup: completed.
- New test committed and read back: completed.
- Runtime pytest, lint and type checks: NOT RUN in this connector-only session; no local Python runtime is exposed here.
- No runtime pass count is claimed.

Run locally:
```bash
cd agent-platform
python -m venv .venv-mcp-v2
. .venv-mcp-v2/bin/activate
python -m pip install -e '.[dev]'
python -m pip install 'mcp==2.4.1'
pytest -q tests/test_mcp_sdk_v2_stdio.py tests/test_mcp_sdk_v2_stdio_integration.py tests/test_mcp_sdk_v2_stdio_cancellation.py
```

## Remaining risks
- The tests use a fake SDK client; real SDK subprocess timeout/cancellation behavior still needs execution in the isolated v2 environment.
- Production registry and Streamable HTTP remain on SDK v1.
- MCP server lifecycle, OAuth, resources/prompts, progress, and end-to-end approval integration are not yet complete.
- GitHub MCP credentials are not configured or claimed.
- General coding and Linux kernel benchmark results are unchanged.
- No hosted CI was added.

## Next milestone
Execute the v2 contract tests and real stdio subprocess fixture in a clean isolated environment. Then add a v2 Streamable HTTP adapter behind the same host-owned catalog, grant, approval and audit boundary. Keep v2 out of the default registry until cancellation, timeout, reconnect, malformed output and approval-gated write acceptance tests pass.

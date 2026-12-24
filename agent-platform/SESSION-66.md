# Session 65 — stateless MCP concurrent request correlation

Date: 2026-12-24

## Repository inspection

Re-read the current agent-platform README, implementation matrix, stateless HTTP transport, approval inbox implementation and existing MCP HTTP contract tests on the active development branch. The transport already assigns monotonically increasing JSON-RPC IDs and validates each response ID, but no regression exercised overlapping calls whose responses arrive out of order.

## Shipped artifact

Added `tests/test_mcp_stateless_concurrency.py`. The test uses HTTPX `MockTransport` and `asyncio.gather` to issue two concurrent requests on one stateless MCP connection. The fixture deliberately delays the first request so the second response arrives first. It asserts unique request IDs and correct result association.

## Alternatives and threat review

Serializing requests behind a lock is simpler but sacrifices concurrency. Random IDs add complexity without benefit here. Monotonic IDs plus strict response-ID validation are selected. The regression covers out-of-order completion, not multi-process coordination, cancellation, retries or live-server interoperability. Tool output remains untrusted; writes still require the shared grant/schema/approval/audit boundary.

## Changed paths

- `agent-platform/tests/test_mcp_stateless_concurrency.py`
- `agent-platform/SESSION-66.md`

Test commit: `6a48ccee3399508ec580963401fc8e48b05a6a48`.

## Verification

GitHub API create/write succeeded for the test. No Python checkout/runtime is exposed by the repository connector, so pytest, Ruff, mypy, Docker, live MCP, browser E2E and security scans were not run. No pass count is claimed. The test is authored, not runtime-tested.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_mcp_stateless_concurrency.py tests/test_mcp_stateless_http.py tests/test_stateless_result_envelopes.py
```

## Current MCP specification check — 2026-12-24

The current official MCP revision is `2026-07-28`. It removes protocol-level HTTP sessions and the initialize handshake, carries protocol/client metadata per request, defines `Mcp-Method`/`Mcp-Name` routing headers, requires JSON Schema 2020-12 support, and prohibits automatic network dereferencing of external schema references. Sources: https://modelcontextprotocol.io/specification/2026-07-28/basic ; https://modelcontextprotocol.io/specification/2026-07-28/changelog ; https://blog.modelcontextprotocol.io/posts/2026-07-28/.

## Benchmark impact and remaining risks

No general coding or Linux kernel benchmark was executed; no model quality, token, latency or cost improvement is claimed. This adds one deterministic concurrency regression but does not close the MCP acceptance matrix. The stateless transport remains experimental; MRTR, subscriptions, OAuth, complete registry integration and runtime conformance are outstanding. The overall product is not production-ready.

## Next milestone

Run MCP HTTP tests in a real checkout; add cancellation/timeout and disconnect/reconnect integration tests; then connect stateless transport to registry lifecycle with explicit protocol routing. No hosted CI added; curriculum and workflow-platform prototype remain untouched; no GitHub MCP credentials are configured by this work.

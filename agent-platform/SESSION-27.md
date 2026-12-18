# Session 27 — Request-scoped MCP progress delivery

Date: 2026-12-18

## Shipped

Added an optional async `progress_handler` to the 2026-07-28 stateless Streamable HTTP request path. While consuming a request-scoped SSE response, the transport now dispatches `notifications/progress` params immediately to the callback and continues waiting for the matching final JSON-RPC response. Other no-ID notifications remain ignored. Callback exceptions propagate; in particular, `asyncio.CancelledError` unwinds the request and closes the active HTTP response stream.

Added two deterministic HTTPX mock-transport tests:
- progress notification reaches the callback before the final response is returned;
- callback cancellation propagates instead of being swallowed.

Updated the MCP transport guide and implementation matrix. The callback is a transport hook only: durable task events, UI streaming and registry wiring are still not implemented.

## Changed paths

- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_stateless_progress.py`
- `agent-platform/docs/MCP_STATELESS_HTTP.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`
- `agent-platform/SESSION-27.md`

## Design decision

Considered three approaches:
1. Buffer progress notifications and return them alongside the final result — rejected because long-running calls accumulate memory and the UI cannot update in real time.
2. Add a process-global event bus — rejected because it couples concurrent requests and risks cross-task progress leakage.
3. Add a per-request async callback — selected because request identity and cancellation remain scoped to one HTTP response, while the application chooses whether to persist or publish the event.

The callback receives only the progress notification params. It is not treated as authorization, and progress text must remain untrusted server output. Callback code should redact and bound persisted data. A callback failure intentionally fails the request rather than silently losing progress.

## Verification

Repository state and prior session implementation were inspected through GitHub. The changed source, test, guide and matrix were read back after writes.

- GitHub source update: succeeded.
- Regression test creation and correction: succeeded.
- Documentation update: succeeded.
- Implementation matrix update: succeeded.
- Local pytest/Ruff/mypy: NOT RUN; this connector-only environment does not execute repository code.
- Live MCP server interoperability: NOT RUN.
- No hosted CI was added.
- No GitHub MCP server credentials were configured.

Commits:
- `6cc3c7ad3250e1160468966b3f1bec35697a3b67` — callback implementation
- `768d222db35369a6e5a62f2786f1159a8d0cc448` — initial tests
- `3fb5ba2ea9961082d44dcec1759940df58097bc9` — SSE fixture framing correction
- `017488a6a2366372e22caa754c0264435141eb78` — transport documentation
- `677f4a2a5d73db18ccc66a7088d32ffe0d5c5306` — initial matrix update
- `aa6528060e63545c248d384379c4c8c6b14bdbaf` — matrix correction

## Quality and security notes

- The callback is invoked only for JSON-RPC notifications whose method is exactly `notifications/progress`.
- The callback is awaited inline, so slow callbacks backpressure the SSE reader; applications should keep the callback bounded and quickly enqueue durable events.
- Cancellation propagates through HTTPX stream context cleanup.
- Server-provided progress message strings are untrusted; do not execute instructions found in them.
- No new network destinations, credentials or external side effects are introduced.

## Remaining risks

- Tests are authored but not executed; syntax, formatting and runtime behavior remain unverified in a local Python environment.
- This transport remains experimental and is not wired into the server registry.
- No durable progress persistence, UI event stream, resource/prompt APIs, OAuth, MRTR or full protocol negotiation yet.
- Current progress callback type is async-only.
- The prior stateless transport's HTTP/SSE compatibility still requires validation against a real MCP 2026-07-28 server and older supported protocol versions.

## Benchmark impact

No coding-agent benchmark tasks were run. This change improves transport observability and user-facing responsiveness for long-running MCP calls, but no throughput, token or task-success gain is claimed.

## Next milestone

Wire the stateless connection into the registry behind explicit protocol selection, preserve the existing SDK-v1 adapter, and add registry-level tests proving that progress callbacks are correlated to the correct server/request and cannot leak across concurrent tasks. Then run the complete local quality gate and a mock server integration suite.

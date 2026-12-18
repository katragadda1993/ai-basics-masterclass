# Session 25 — incremental MCP Streamable HTTP SSE

Date: 2026-12-18

## Repository inspection

Inspected the latest stateless HTTP transport, its regression suite, README and transport compatibility notes. The prior implementation buffered the complete SSE body via `response.text` before parsing. That contradicted the desired live-stream handling and meant cancellation during an active response could not be exposed correctly to the parser.

## Shipped

1. Replaced buffered `AsyncClient.post` response handling with `AsyncClient.stream`.
2. JSON responses remain supported; JSON bodies are read only on the JSON response path.
3. SSE events are consumed incrementally with `aiter_lines`; keepalives and non-data metadata are ignored.
4. Request-scoped progress/log notifications without a JSON-RPC ID are skipped while awaiting the final response matching the originating request ID.
5. Enforced a 1 MiB per-SSE-event limit to prevent an untrusted server from growing a single event without bound.
6. The existing configured deadline wraps the full streaming lifetime. Caller cancellation exits the stream context and propagates; no implicit retries are introduced.
7. Added regression tests for chunked streaming with a progress notification and for oversized events.
8. Updated README and MCP transport notes to distinguish incremental parsing from application-level progress callbacks.

## Alternatives considered

- Keep buffering the full body: rejected; memory grows with the response and cancellation cannot be handled at event boundaries.
- Parse SSE after collecting all lines: rejected for the same reason.
- Consume line-by-line, discard unrelated notifications, validate the matching response ID, and bound individual events: selected. It gives bounded per-event memory and allows the surrounding timeout/cancellation to close the active stream.

## Failure and adversarial analysis

- A malformed JSON event fails closed; it is not passed to the model.
- Notifications without IDs are not mistaken for the final response.
- A response carrying a different request ID is rejected.
- Oversized events are rejected before JSON decoding.
- Timeout/cancellation does not trigger a retry because a remote tool call may already have executed.
- A stream that never sends a final response remains bounded by the configured request deadline.
- Progress events are currently discarded rather than surfaced through a callback; this is explicitly documented.
- The per-event limit does not bound total stream duration by itself; the configured hard deadline bounds total consumption.

## Changed paths

- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_stateless_http.py`
- `agent-platform/docs/MCP_STATELESS_HTTP.md`
- `agent-platform/README.md`
- `agent-platform/SESSION-25.md`

## Commits

- Transport streaming: `c5d4bd64444c7cc398c1ca126b204817afdb7fb3`
- Incremental SSE tests: `36c1f1386df7548b5fc939bcfa312743568603c1`
- Transport documentation: `144c208b459f394f29bbececd7171cb736cb0bb6`
- README status: `7b95577edac7653a71b57858556d50c76b96b335`
- SSE fixture newline correction: `478ebc8fb82ffde58784a51066dd0c1f6e0ccd5d`

## Verification

GitHub read-back is available. The updated test file was fetched after the newline correction to ensure the chunk fixture uses actual Python newline escapes rather than literal backslash characters. The repository runtime is not available in this connector session, so pytest, Ruff and mypy were not executed. No pass count is claimed.

Run locally:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_stateless_http.py
ruff check agent_platform/mcp tests
mypy agent_platform/mcp
```

## Benchmark impact

No model benchmark was run. Coding-agent benchmark impact is unmeasured. This is a transport reliability improvement only.

## Status and remaining risks

- Implemented in source: incremental SSE consumption, per-event size bound, request-ID matching, hard deadline over stream lifetime, and cancellation propagation through the HTTP stream context.
- Regression tests authored: chunked response with progress notification; oversized SSE event.
- Runtime-tested: pending.
- Not yet implemented: progress callback surface, registry lifecycle integration, capability-change catalog invalidation, protocol negotiation/discovery, MRTR, subscriptions, OAuth and real server interoperability.
- The web UI, durable workflow engine, provider gateway, Docker deployment and VS Code extension remain incomplete.
- GitHub MCP credentials are not configured by this work.

## Next milestone

Wire discovered-tool catalog invalidation and transport lifecycle into the registry. In parallel, begin model capability profiles and mocked provider protocol contract tests; preserve the separate fixed general coding and Linux kernel/driver benchmark workstreams.

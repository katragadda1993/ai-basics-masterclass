# Session 26 — SSE multiline event parsing regression

Date: 2026-12-18

## Repository inspection

Inspected the latest stateless Streamable HTTP transport, its tests, README and transport notes. The transport was incrementally reading SSE events, but joined multiple `data:` fields using the literal two-character sequence backslash+n rather than an actual newline. This violated Server-Sent Events event-data assembly and could reject otherwise valid JSON-RPC responses split across data fields.

## Shipped

- Corrected SSE event assembly to join data fields with an actual newline.
- Added a regression test where one JSON-RPC response is split across two SSE `data:` lines.
- Corrected transport documentation that had stale claims that SSE was buffered and header extraction was absent.
- Read back all three changed files through GitHub after committing and verified the expected source line, regression test name and documentation statements.

## Design alternatives

1. Concatenate data fields without a separator: rejected; not SSE semantics.
2. Join data fields with a literal backslash+n: rejected; this produces invalid JSON for split events.
3. Join data fields with LF as required by SSE: implemented.

## Security and failure analysis

Malformed multi-line payloads still fail JSON decoding closed. The response ID remains checked against the originating request. The event-size limit remains in place. Timeout and cancellation continue to close the active stream; no retry is added because a tool call may already have executed.

## Changed paths and commits

- `agent-platform/agent_platform/mcp/stateless_http.py` — `32eded58b21d1b641e6990c994d05120484ecde2`
- `agent-platform/tests/test_mcp_stateless_http.py` — `9a880507571f129f47ca2df397a1808442a37a37`
- `agent-platform/docs/MCP_STATELESS_HTTP.md` — `305acf5599e11867a854bff319a8b62c081749eb`
- `agent-platform/SESSION-26.md` — this report

## Verification

GitHub read-back succeeded for all three implementation/test/documentation files. No Python runtime is available in this connector session; pytest, Ruff and mypy were not executed. Therefore runtime pass counts are pending, not claimed.

Run locally:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_stateless_http.py
ruff check agent_platform/mcp tests
mypy agent_platform/mcp
```

## Benchmark impact

No model or coding-agent benchmark was run. This is a correctness fix to MCP SSE interoperability. The added regression task protects the SSE framing layer, but overall benchmark impact remains unmeasured.

## Remaining risks

- Application progress callbacks and registry lifecycle integration remain incomplete.
- Protocol negotiation, MRTR, resources/prompts, subscriptions and OAuth remain unimplemented.
- No real MCP server interoperability test was run.
- GitHub MCP credentials are not configured by this work.
- Web UI, durable workflow engine, model gateway, Docker deployment and VS Code extension remain incomplete.

## Next milestone

Expose request-scoped progress through a typed callback without weakening request-ID validation or cancellation semantics; then connect the stateless transport to registry lifecycle and catalog invalidation. Continue the model capability probe and separate general/Linux-kernel benchmark workstreams.

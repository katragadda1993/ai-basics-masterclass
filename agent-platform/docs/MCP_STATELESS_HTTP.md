# MCP stateless HTTP transport (2026-07-28)

This is an isolated, experimental transport implementation. It is intentionally
separate from `MCPHTTPConnection`, which remains the SDK-v1 session adapter.

## Implemented in this slice

- One HTTP POST per JSON-RPC request; no initialize handshake or session ID.
- `MCP-Protocol-Version`, `Mcp-Method`, and `Mcp-Name` request headers.
- Protocol version, client identity and client capabilities in request
  `params._meta`.
- JSON responses and request-scoped SSE responses consumed incrementally (no whole-response buffering).
- `tools/list` cursor pagination with repeated-cursor and page-count guards.
- `tools/call`, bounded HTTP timeout covering the full SSE stream, caller cancellation propagated by closing the response stream, redirects disabled, endpoint host grant,
  HTTPS for remote hosts and literal-loopback-only HTTP.
- Progress/log notification events are skipped while waiting for the matching final JSON-RPC response; each SSE event has a 1 MiB default size bound.\n- Injected `httpx.AsyncBaseTransport` for deterministic contract tests.
- Base64 sentinel encoding for unsafe Mcp-Name and Mcp-Param-* values.
- Recursive x-mcp-header validation for properties-only paths, including nested
  objects; invalid annotations are rejected per-tool rather than failing the
  entire tools/list page.
- Extraction of string, boolean and safe-integer values from call arguments;
  absent and null values are omitted. The caller must pass the discovered tool
  inputSchema to call_tool(..., input_schema=schema).


## Deliberate limitations

This is not yet a complete MCP 2026-07-28 client. It does not yet implement
`server/discover`, protocol-version negotiation, Multi Round-Trip Requests,
resources/prompts, subscriptions, streaming progress callbacks, custom
`x-mcp-header` extraction, Base64 sentinel encoding for non-ASCII header
values, OAuth, or registry lifecycle integration. SSE is currently buffered
before parsing; it is not a live progress stream. HTTP errors are classified
only by status, not yet by structured MCP error payload. These limitations
must remain visible in the product UI and compatibility matrix.

The transport only mirrors parameters when the caller supplies the discovered schema to the invocation method; registry-level propagation is not wired yet. Schema validation and extraction are covered by authored tests, but have not been executed in this environment.

The HTTPX dependency is pinned directly. The adapter's endpoint allowlist is
not a substitute for DNS pinning or outbound firewall policy. Never expose
arbitrary user-controlled endpoint URLs without operator-owned host grants.

## Focused contract tests

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_stateless_http.py
```

No test execution or live-server interoperability is claimed from the GitHub
connector environment.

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

This is not yet a complete MCP 2026-07-28 client. It now implements a validated `server/discover` request and exposes the advertised
protocol versions, capabilities, server identity and cache metadata to the caller.
It provides `negotiate_protocol()` for deterministic selection among versions implemented by this adapter (currently only `2026-07-28`), and fails closed when the server advertises no compatible version. This does not negotiate legacy initialization-based versions; callers must route those servers to the separate SDK-v1 transport. It does not yet implement Multi Round-Trip Requests,
resources/prompts, subscriptions, OAuth, or registry lifecycle integration. Matching progress notifications are validated even without an async
`progress_handler`; when supplied, the callback receives notification parameters
without the opaque progress token. Matching progress values must be finite and
strictly increase during the request; optional totals must be finite, positive and
at least the reported progress. The transport does not persist progress or render it in a UI. HTTP errors are classified by status rather
than decoded into structured MCP error payloads.

The SSE parser follows the event-stream rule that multiple `data:` fields in
one event are joined with a newline. It consumes events incrementally, bounds
each event to 1 MiB by default, validates the final response ID, and rejects
malformed JSON. The caller's request deadline bounds total stream lifetime;
cancellation closes the active response stream. These transport-level
behaviors do not yet provide durable task cancellation or UI progress.

The adapter's endpoint allowlist is not a substitute for DNS pinning or
outbound firewall policy. Never expose arbitrary user-controlled endpoint
URLs without operator-owned host grants.

## Focused contract tests

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_stateless_http.py
```

No test execution or live-server interoperability is claimed from the GitHub
connector environment.


## Progress callback example

The callback is deliberately request-scoped and async so the application can
persist a progress event or publish it to its task stream without blocking the
SSE parser with synchronous UI work:

```python
async def on_progress(params: dict[str, object]) -> None:
    await task_events.append({"kind": "mcp_progress", "data": params})

result = await connection.request(
    "tools/call",
    {"name": "index", "arguments": {"path": "."}},
    progress_handler=on_progress,
)
```

If the callback raises `asyncio.CancelledError`, cancellation propagates and
the active HTTP response stream is closed. Callback failures are not silently
swallowed; callers should classify and report them as application failures.


## Request-scoped progress-token isolation

Each request now supplies a unique `progressToken` in `params._meta`. The SSE reader dispatches only `notifications/progress` carrying that exact token; notifications for other active requests are ignored even if a server accidentally multiplexes them onto the response. Matching progress values must be numeric (booleans are rejected); when a total is present it must be positive and cannot be lower than the reported progress. Applications should still validate and bound message text before persisting it. This is correlation, not authentication: the server remains untrusted.


## Server discovery contract

Call `await connection.discover()` before selecting a protocol version when the
server supports the 2026-07-28 stateless transport. The method validates that
the response advertises a non-empty, duplicate-free
`supportedVersions` list, object-valued `capabilities` and
optional `_meta.io.modelcontextprotocol/serverInfo` when present, a non-negative integer `ttlMs`, and a `cacheScope` of
`public` or `private`. It returns the validated discovery document; it does
not silently downgrade, persist cache entries, or claim that the registry has
negotiated and activated a protocol. Callers must compare the advertised
versions with their own supported versions and fail closed if there is no
intersection.


## Specification wire-shape correction — 2026-12-19

The discovery response uses `supportedVersions` (not `supportedVersions`). Server identity is carried in `_meta.io.modelcontextprotocol/serverInfo`, not a top-level `serverInfo` property. The parser and fixture tests now match the published 2026-07-28 wire format. This remains discovery validation only; protocol negotiation and registry activation are not implemented.


## Protocol selection

Call `await connection.negotiate_protocol()` after opening the connection and
before listing tools or invoking operations. The adapter's supported-version
preference list is explicit and contains only versions whose wire semantics it
implements. Discovery advertising an older version is not treated as proof of
compatibility: the adapter fails closed rather than sending stateless requests
to an initialization-based server. Legacy servers must use the separate SDK-v1
transport. The negotiated version is used consistently in request `_meta`
and the `MCP-Protocol-Version` header.


## Discovery result envelope validation — 2026-12-22

The stateless adapter now requires the 2026-07-28 `server/discover` response to
include `resultType: "complete"`. The protocol schema requires a result type;
this adapter does not implement Multi Round-Trip Requests, so an
`input_required`, missing, or unknown result type fails closed rather than
being mistaken for a completed discovery response. Contract tests cover all
three negative cases and the valid complete response. See the official
[Discovery specification](https://modelcontextprotocol.org/specification/2026-07-28/server/discover).


## Result envelope enforcement — 2026-12-22

The shared stateless request path now validates `resultType` for every
successful JSON-RPC result, not only discovery and list methods. A result
marked `input_required` raises an explicit `NotImplementedError` because
this adapter does not yet implement Multi Round-Trip Requests. Missing or
unknown result types fail with `ValueError`. This prevents interim server
requests from being mistaken for completed tool output and passed into the
agent as trusted results.

Contract coverage: `tests/test_stateless_result_envelopes.py` exercises
complete, input-required, missing and unknown result types using HTTPX
MockTransport. Tests are committed but have not been executed in the remote
GitHub editing environment.

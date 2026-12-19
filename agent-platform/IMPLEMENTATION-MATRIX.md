# Implementation matrix

Status meanings: **implemented** means source exists; **tested** means tests have actually run in a supported environment; **experimental** means partial behavior without release guarantees; **planned** means not implemented.

| Capability | Status | Evidence / limitation |
|---|---|---|
| Python package metadata | implemented | Direct dependencies pinned; no transitive lockfile yet |
| MCP stdio subprocess client | experimental | Official SDK adapter; allowlisted command, bounded argv, timeout and workspace cwd containment; runtime tests not run |
| MCP Streamable HTTP client | experimental | Official SDK v1 transport; exact host allowlist, HTTPS except literal loopback, URL credential/query/fragment rejection, bounded timeouts; endpoint-policy tests authored, no live HTTP integration run |
| MCP server lifecycle registry | experimental | Injectable policy-enforcing factory; stdio and HTTP config union; stateless connections exposing `negotiate_protocol()` are discovered/negotiated before `tools/list`; legacy SDK connections retain their SDK handshake; negotiation failure closes transport and marks entry failed; tests authored, not executed; no durable config or reconnect supervisor |
| Privacy-safe diagnostic trace schema | implemented | Bounded metadata and credential redaction; tests authored, not executed |
| MCP catalog cache | implemented | Deterministic digest; schema normalization, operator risk labels and defensive deep-copy isolation |
| MCP dispatch audit outage semantics | implemented | Preserves already-determined result/error if post-outcome audit callback fails; warning only, not durable transactional audit |
| MCP JSON Schema validation | implemented | Validation before dispatch; schema reads and returned arguments are deep-copy isolated |
| MCP read/write grants | experimental | Exact server/tool/risk grants; tools default to write |
| Durable approvals | experimental | SQLite WAL, operator/server/tool/argument/catalog-fingerprint-bound, expiring, single-use tickets; legacy rows without fingerprints cannot authorize new gated calls |
| Credential-free GitHub-shaped MCP fixture | implemented | Local fixture only; not official GitHub integration |
| Transport-neutral MCP connection contracts | implemented | Structural interfaces for connection, manager and factory |
| MCP request-scoped SSE progress validation | implemented | Per-request token correlation; matching notifications are validated for finite, strictly increasing values even without a subscriber; optional totals must be finite/positive and >= progress; opaque correlation token is stripped before callback; durable task/UI progress integration remains planned; regression test authored but not executed |\n| MCP resource/prompt listing, subscriptions and reconnect supervisor | planned | Not implemented |
| MCP OAuth flow | planned | Secret-backed static headers can be injected; OAuth lifecycle not implemented |
| MCP 2026-07-28 stateless HTTP protocol | experimental | Separate HTTPX adapter implements per-request POST metadata/routing headers, JSON/SSE final response parsing, validated server/discover metadata using the published wire field names (`supportedVersions` and `_meta.io.modelcontextprotocol/serverInfo`), tools/list cursor pagination and tools/call. Not wired into registry; MRTR, subscriptions, OAuth, durable task/UI progress, full cancellation/negotiation and registry wiring remain absent; request-scoped async progress callback is implemented; tests authored, not executed |
| Authenticated approval inbox / CSRF | planned | No browser-facing consequential invocation |
| Provider capability profile | implemented | Tri-state evidence and deterministic fingerprints; immutable mapping enforced; active network probes not implemented |
| Chat Completions tool-call normalization | implemented | Strict single-choice assistant normalization |
| Tool-result association | implemented | Exact call-ID association and fail-closed validation |
| Responses API / streaming event adapter | planned | No Responses parser or streaming assembler |
| Repository-aware coding workflow / sandbox | planned | Not implemented |
| Web UI / Docker Compose / VS Code extension | planned | Not implemented |
| Quality gate / clean-install smoke test | planned | No local execution environment in this session |

Do not infer deployment readiness from the presence of the package core.

| Shared MCP invocation gate | experimental | Central schema validation; opaque credential resolved to canonical subject by injected trusted authenticator; exact subject/server/tool/risk grants; argument-bound single-use approval; pre-transport checks; audit callback and dispatch timeout/cancellation. Authentication-order regressions authored but not executed |

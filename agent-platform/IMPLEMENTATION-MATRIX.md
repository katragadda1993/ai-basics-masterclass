# Implementation matrix

Status meanings: **implemented** means source exists; **tested** means tests have actually run in a supported environment; **experimental** means partial behavior without release guarantees; **planned** means not implemented.

| Capability | Status | Evidence / limitation |
|---|---|---|
| Python package metadata | implemented | Direct dependencies pinned; no transitive lockfile yet |
| MCP stdio subprocess client | experimental | Official SDK adapter; allowlisted command, bounded argv, timeout and workspace cwd containment; runtime tests not run |
| MCP Streamable HTTP client | experimental | Official SDK v1 transport; exact host allowlist, HTTPS except literal loopback, URL credential/query/fragment rejection, bounded timeouts; rejects special-use IP literals; DNS resolution pinning and egress enforcement remain outstanding |
| MCP server lifecycle registry | experimental | Injectable policy-enforcing factory; stdio and HTTP config union; stateless connections exposing `negotiate_protocol()` are discovered/negotiated before `tools/list`; legacy SDK connections retain their SDK handshake; no durable config or reconnect supervisor |
| Privacy-safe diagnostic trace schema | implemented | Bounded recursive redaction across the complete serialized record (stage/outcome/provider/model/metadata); regression test authored, not runtime-verified |
| Diagnostic failure classification | implemented | Stable error-code precedence prevents model-gateway protocol failures from being mislabeled as model reasoning failures; tests authored, not runtime-verified |
| MCP catalog cache | implemented | Deterministic digest; schema normalization, operator risk labels and defensive deep-copy isolation |
| MCP dispatch audit outage semantics | implemented | Preserves already-determined result/error if post-outcome audit callback fails; warning only, not durable transactional audit |
| MCP JSON Schema validation | implemented | Validation before dispatch; schema reads and returned arguments are deep-copy isolated |
| MCP read/write grants | experimental | Exact server/tool/risk grants; tools default to write |
| Durable approvals | experimental | SQLite WAL, operator/server/tool/argument/catalog-fingerprint-bound, expiring, single-use tickets; legacy rows without fingerprints cannot authorize new gated calls |
| Credential-free GitHub-shaped MCP fixture | implemented | Local fixture only; not official GitHub integration |
| Transport-neutral MCP connection contracts | implemented | Structural interfaces for connection, manager and factory |
| MCP request-scoped SSE progress validation | implemented | Per-request token correlation; matching notifications are validated; durable task/UI progress integration remains planned |
| MCP resource/prompt listing, subscriptions and reconnect supervisor | planned | Not implemented |
| MCP OAuth flow | planned | Secret-backed static headers can be injected; OAuth lifecycle not implemented |
| MCP 2026-07-28 stateless HTTP protocol | experimental | Separate HTTPX adapter implements per-request POST metadata/routing headers, JSON/SSE parsing, discovery and bounded cursor pagination; special-use IP literal checks now match the SDK v1 adapter. Not wired into registry; DNS hostname resolution/pinning, MRTR, subscriptions, OAuth and end-to-end acceptance tests remain incomplete |
| Authenticated approval inbox / CSRF | planned | No browser-facing consequential invocation |
| Provider capability profile | implemented | Tri-state evidence and deterministic fingerprints; active network probes not implemented |
| Chat Completions tool-call normalization | implemented | Strict single-choice assistant normalization |
| Tool-result association | implemented | Exact call-ID association and fail-closed validation |
| Responses API / streaming event adapter | planned | No Responses parser or streaming assembler |
| Repository-aware coding workflow / sandbox | planned | Not implemented |
| Web UI / Docker Compose / VS Code extension | planned | Not implemented |
| Quality gate / clean-install smoke test | planned | No local execution environment in this session |

Do not infer deployment readiness from the presence of the package core.

| Shared MCP invocation gate | experimental | Central schema validation; opaque credential resolved to canonical subject by injected trusted authenticator; exact subject/server/tool/risk grants; argument-bound single-use approval; pre-transport checks; audit callback and dispatch timeout/cancellation. Authentication-order regressions authored but not executed |


## MCP redirect regression coverage — 2026-12-19

| Capability | Status | Evidence / limitation |
|---|---|---|
| Cross-origin redirect non-following tests | implemented | Added mocked 301/302/303/307/308 coverage for the stateless 2026-07-28 client; verifies only one request is sent and request credentials/body are not replayed to the redirect target. Authored but not runtime-executed. |

| MCP stateless SSE total-stream and line budgets | implemented | Decoded chunks are byte-budgeted before application buffering; each unterminated line is bounded before UTF-8 decoding, with event and total-stream limits retained. Regression test authored but not runtime-executed; HTTPX still allocates each yielded network/decompression chunk before application checks. |

## Provider streaming contract — 2026-12-19

| Capability | Status | Evidence / limitation |
|---|---|---|
| Bounded Chat Completions stream chunk assembly | implemented | `assemble_chat_completion_stream` assembles fragmented assistant content and multiple tool calls by index, validates stable IDs and finish reason, enforces chunk/content/argument/tool-call-count budgets, and reuses strict JSON argument normalization. Unit tests authored; runtime execution pending. |
| SSE framing / provider streaming integration | planned | The assembler accepts decoded JSON chunks only. HTTP/SSE decoding, cancellation and provider adapter wiring remain separate work. |

| Linux kernel/driver benchmark v1 | implemented | Ten fixed tasks with acceptance criteria and weighted scoring, pinned to upstream linux-stable v6.18.68 commit `a3c82e3f4eda6662daba4bc5b67b4078cc76aa60`; task execution and baseline results not yet run |

| MCP transport header ownership | implemented | Stateless 2026-07-28 HTTP config rejects duplicate/case-variant headers and transport-owned framing, routing and MCP headers; authentication/application headers remain allowed. Regression tests authored, runtime execution pending. |


## Benchmark manifests — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| General coding benchmark v1 | implemented | Ten fixed tasks covering bug fixes, navigation, refactoring, compatibility, concurrency, security, parser hardening, performance, tests and dependency migration in `evals/benchmark-v1.json`; synthetic fixture commit must be recorded per campaign. |
| Linux kernel/driver benchmark v1 manifest | implemented | Ten tasks cover probe/remove, call-graph navigation, resource cleanup, locking, interrupts, DMA API, error paths, patch review, KUnit and build diagnosis. This manifest pins upstream `torvalds/linux` commit `10d1066aa67c856816581a4c474dc57db092078e` (2026-12-17); no benchmark run or baseline scores yet. |
| Benchmark runner and baseline report | planned | Manifest and objective acceptance criteria exist; execution harness, fixture creation and measured baseline remain outstanding. |


| Capability | Status | Evidence / limitation |
|---|---|---|
| Bounded active capability-probe orchestration | implemented | Per-feature async callbacks, concurrency/deadline bounds, cancellation propagation, secret-safe failure classification and tri-state profile output. No concrete provider adapter or live probe has run. |

| Local Ollama native chat adapter | implemented | Non-streaming `/api/chat`, exact model ID, optional tool schemas, strict normalization and sanitized transport failures; loopback literal-IP only. MockTransport tests authored, not executed; no live Ollama probe. |


## Provider streaming integration — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Ollama native NDJSON streaming adapter | implemented | Bounded chunk, per-line and total-byte consumption; strict final marker and provider-neutral turn normalization. MockTransport tests authored, not runtime-executed. |
| Incremental UI streaming and tool-result continuation | planned | Adapter currently returns an assembled turn; no live progress channel or tool-loop integration. |

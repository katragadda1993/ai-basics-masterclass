
## Quality-gate record — 2026-12-17 (MCP invocation argument validation)

- Re-inspected the current registry, catalog, focused regression tests, product README and status ledger. The catalog checked schemas on discovery, but did not expose a single reusable pre-invocation validation method for untrusted model-generated arguments.
- Added `CatalogCache.validate_arguments(server_id, tool_name, arguments)`. It rejects unknown tools, non-object arguments and schema-invalid objects; returns a shallow copy of valid arguments; and reports a bounded first validation error with its JSON path. It does not grant permission: the dispatcher must still enforce operator grants and approval separately.
- Added tests for valid arguments, required/minLength/additionalProperties failures, non-object inputs, unknown tool names and input non-mutation.
- Alternatives: trust provider/model JSON (rejected: model output is untrusted); duplicate schema validation in each transport (rejected: inconsistent enforcement); central reusable catalog validator before the shared dispatch/authorization gate (selected). Next integration step is to call this method from the common invocation path, not from individual transports.
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_registry.py`.
- Commits: catalog `f474b27efb6208a4bc9b6ffb9a40c1001884cb01`; tests `cc799198c87645cb1be899fc47103cfb9684eb46`. Both files were fetched after commit; returned blob SHAs verified.
- Verification: GitHub writes and read-back succeeded. No local Python runtime was available through this repository connector. Pytest, Ruff, mypy, package installation, dependency/secret scans and smoke tests were NOT run. No automated pass count is claimed.
- Adversarial cases addressed: unexpected argument type, extra properties, required fields, invalid scalar constraints and tool-name substitution. Schema validation alone does not prevent confused-deputy behavior, prompt injection, or a malicious server changing semantics after discovery; authorization remains independent.
- Benchmark impact: no benchmark run and no accuracy/token/latency claims. This creates a reusable safety primitive for upcoming MCP invocation contract tests.
- Remaining risk: the common invocation path still needs explicit integration verification; no v2 transport or live GitHub server is configured. Runtime verification remains outstanding.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-17 (audit outage / duplicate-side-effect semantics)

- Re-inspected current dispatcher, focused tests, package metadata and implementation matrix before editing. Existing dispatch reported a completed external action as a failure if the post-call audit sink threw; an orchestrator could then retry and duplicate the side effect.
- Added best-effort outcome recording for success, denial and ordinary failure. Audit-sink failure emits a bounded warning but does not replace the already-determined dispatch result/error. Cancellation retains its dedicated propagation path and safe cancellation note.
- Added regression tests for successful invocation with a broken audit sink and denied invocation with a broken audit sink. Existing cancellation/audit-failure tests remain unchanged.
- Alternatives: fail dispatch after the tool call (rejected: ambiguous completion and unsafe retries); silently swallow audit errors (rejected: invisible audit loss); preserve operation outcome and emit a warning (selected). This is still not durable transactional auditing; a production host must alert on warnings and use an outbox/transactional audit design before high-consequence actions.
- Commits: dispatcher `5f64e60a3392862b6fcc965a2dac49126f319d2b`; tests `c47f21b264fb59d2df51b038c89a7e4309543faf`. Both files fetched after commit; returned blobs verified.
- Verification: GitHub write/read-back only. Pytest, Ruff, mypy, package install, secret/dependency scans and application smoke tests were NOT run; no runtime pass is claimed.
- Benchmark impact: no task benchmark executed; no success-rate, latency or token-cost claim. This fixes a retry-safety edge case in the dispatch boundary.
- Remaining risk: best-effort audit can lose outcome records during storage outages. Do not treat warning-only auditing as sufficient for production consequential operations. MCP v2 migration, Streamable HTTP/OAuth, manager lifecycle and browser approval UX remain unimplemented.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-17 (diagnostic credential-format redaction)

- Re-inspected the diagnostic serializer and existing tests. Existing key-name and bearer redaction did not recognize common opaque credentials embedded in otherwise innocently named strings, nor URL user-info credentials.
- Added bounded redaction for GitHub token prefixes, AWS access-key IDs, common `sk-` provider tokens, JWT-shaped values, URL user-info, and password key/value strings. Kept recursive depth/list/string bounds and metadata-only trace design.
- Added regression coverage for each credential family and URL user-info. Existing bearer, nested secret-key, stable failure-classifier and output-bound tests remain.
- Alternatives: redact every long opaque string (rejected: destroys useful diagnostics); rely only on sensitive metadata key names (rejected: misses tokens in endpoint/error text); recognize common credential shapes while retaining strict bounds (selected).
- Commits: implementation `3379d6818c7044ba87e519a758175041f18f2b55`; tests `8ea53246a94d56f2deedc47667cd46732ed86b46`. Both files were fetched after commit; returned blob SHAs match the committed updates.
- Verification: GitHub write and read-back succeeded. No local checkout/runtime is available through this connector session. Pytest, Ruff, mypy, package install, secret scan, dependency scan and application smoke test were NOT run. No automated pass is claimed.
- Security limits: pattern-based redaction is not a secrets vault and cannot guarantee recognition of arbitrary, encoded, split or proprietary credentials. Producers must still avoid passing raw request headers, prompts, environment dumps or full tool payloads into metadata. Diagnostic output remains untrusted and should be access-controlled.
- Benchmark impact: no model/task pass rate, latency or token-cost measurement. This reduces known diagnostic leakage patterns only.
- Next: execute focused diagnostics tests in a clean local checkout, then connect trace creation to provider request/response normalization using explicit allowlisted fields. Continue MCP approval identity/CSRF and end-to-end acceptance work; browser-facing consequential invocation remains disabled until authenticated review is complete.
- No hosted CI added. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.


## Quality-gate record — 2026-12-17 (transport-neutral MCP contract)

- Inspected the current registry, stdio adapter, package metadata, tests, and latest session report before editing. The registry depended on a concrete manager shape and untyped `Any`, making a second transport adapter easy to wire incorrectly.
- Added `agent_platform/mcp/connection_protocol.py`: runtime-checkable structural protocols for connection operations, async lifecycle managers, and policy-enforcing factories. Updated the registry to type its factory, manager and active connection against these contracts. Added an in-memory structural contract test.
- Alternatives: keep registry coupled to SDK v1 concrete classes (rejected: blocks transport substitution); make registry construct transports (rejected: would move executable/network policy into lifecycle code); define narrow structural contracts and retain injected factory (selected).
- Security/recovery review: protocol types confer no permission; tool schemas and annotations remain untrusted; operator risk overrides and approval dispatch remain authoritative. The mandatory factory still owns command/endpoint allowlisting. No retry loop was added, avoiding duplicate startup side effects. Existing per-server lock still serializes lifecycle calls.
- Commits: contract `03be8f9c05c8dd4aaabd67f85bbc9d2fb05d7123`; registry typing `9a188b80b817637cc74efa17fc85eec0a66f397b`; contract test `9fb0e9fdd58c99ba81e6454f7fb5ce2073e9d70c`.
- Verification: GitHub writes succeeded. Source/test read-back and commit verification are pending in this run; no local Python runtime is exposed by the repository connector. Pytest, Ruff, mypy, dependency/security scans and smoke tests were NOT run. No pass count is claimed.
- MCP public-spec note: the official 2026-07-28 revision defines stateless request/response Streamable HTTP with POST and request-scoped SSE, and changes cancellation behavior; this code intentionally defines only a transport-neutral seam, not that transport. SDK v1.26 remains pinned, so v2 protocol compatibility is not claimed.
- Benchmark impact: no benchmark executed; no accuracy, latency or token savings claimed. The seam enables isolated transport contract tests before adding HTTP.
- Remaining risks: no Streamable HTTP/OAuth adapter, durable registry config, catalog notification invalidation, resource/prompt/pagination support, authenticated approval UI, or executable end-to-end acceptance suite. No GitHub MCP server or credentials are configured.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-17 (provider capability profile contract)

- Inspected the current product README, status ledger, package metadata, diagnostic schema and MCP catalog implementation. The provider capability milestone had no shared typed representation; absent probe evidence could otherwise be mistaken for support.
- Added an immutable provider/model profile contract with explicit supported/unsupported/unknown states for Chat Completions, Responses API, tool calling, parallel calls, structured outputs, streaming, cancellation, token accounting and reasoning controls. Added deterministic canonical serialization and SHA-256 fingerprinting; unknown/malformed evidence is not promoted to support.
- Added focused tests for evidence normalization, unknown defaults, deterministic fingerprints, changed-evidence invalidation, invalid limits, invalid feature names and frozen profile fields.
- Alternatives: infer capability from provider/model naming (rejected: false positives); use a Boolean matrix (rejected: cannot represent unprobed state); use tri-state evidence with stable fingerprints (selected). Live probe adapters remain separate so this contract does not silently send prompts to configured endpoints.
- Changed paths: `agent-platform/agent_platform/provider_capabilities.py`, `agent-platform/tests/test_provider_capabilities.py`, `agent-platform/docs/PROVIDER_CAPABILITIES.md`.
- Commits: implementation `164472b1fc6e7bb4a5fa05548f9b492906f4a367`; tests `8752bde25c0e96f454028fae3cc809502840dc5e`; documentation `cce1862ed5ad0d58df06ab82527608de3abb11a0`. All three files were fetched after commit; returned blob SHAs verified.
- Verification: GitHub write/read-back only. No local checkout or Python runtime is exposed in this connector session; pytest, Ruff, mypy, package install, dependency/secret scans and smoke tests were NOT run. No automated pass count is claimed.
- Benchmark impact: benchmark not executed; no accuracy, token, latency or model-comparison claim. This supplies the common data contract needed for provider contract tests and honest model comparisons.
- Remaining risks: these are evidence records, not active probes; no Chat Completions/Responses API adapters, streaming/tool-call protocol harness, provider failure classification integration or local-only egress test added in this slice. Existing MCP approval audit remains best-effort under audit-store failure. MCP v2 Streamable HTTP/OAuth and browser approval UI remain outstanding.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.


## Quality-gate record — 2026-12-17 (provider tool-call normalization)

- Re-inspected current status, capability profile, diagnostics, MCP registry, catalog, SDK adapter and package metadata. The capability profile existed but no strict response normalizer protected the future dispatcher from malformed or mis-associated model tool calls.
- Added `agent_platform/provider_contracts.py`: strict Chat Completions single-choice assistant-turn normalization; validates role, IDs, function names, JSON-object arguments and finish-reason consistency. Added result association by exact tool-call ID, rejecting missing, foreign and duplicate results and malformed error flags. Added negative and multi-call tests plus a contract note.
- Alternatives: pass provider SDK objects directly to the agent loop (rejected: provider-specific shapes leak into orchestration); permissively coerce malformed JSON (rejected: model output could invoke a different operation); normalize into a small typed contract and fail closed (selected).
- Changed paths: `agent-platform/agent_platform/provider_contracts.py`, `agent-platform/tests/test_provider_contracts.py`, `agent-platform/docs/PROVIDER_CONTRACTS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `fa5dafda188bec7880c43f1bb74ebec4dbd0d2ed`; tests `13b7291f42d73b6cd6bd51fcd79ea9abb5794f20`; documentation `594a67ee34427b947573c8f01b4650b6c82f7360`; stricter result flag validation `035a3ad3843a4f5a4627343682bec28a1eba3f62`; matrix `1a0981606af8bb8226913ef595be0d2d90c7846a`.
- Verification: GitHub writes completed. Local pytest, Ruff, mypy, install, security scans and smoke tests were not available and were NOT run. No automated pass count is claimed.
- Public-spec check: on 2026-12-17, the official MCP 2026-07-28 revision remains the current published revision found. It removes protocol-level sessions and the standalone GET stream; Streamable HTTP uses per-request POST with JSON or request-scoped SSE, required `MCP-Protocol-Version`, `Mcp-Method` and applicable `Mcp-Name` headers. Source: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx. This product still has no Streamable HTTP adapter; SDK v1.26 is pinned.
- Benchmark impact: no benchmark run and no model success, token, cost or latency claims. This establishes a fail-closed seam before tool dispatch and future provider-specific adapters.
- Remaining risks: no Responses API normalization, streaming delta assembly, provider live probes, end-to-end agent loop or executable local quality gate. MCP approval identity/CSRF and durable transactional audit remain priority security work.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-17 (Streamable HTTP MCP adapter)

- Re-inspected the latest status ledger, session 16 report, package metadata, SDK stdio adapter, transport protocols, registry and tests before editing. The prior session identified a transport adapter as the next smallest milestone.
- Added agent_platform/mcp/http_client.py: official MCP Python SDK v1 Streamable HTTP adapter, exact hostname allowlist, HTTPS for remote hosts, literal loopback-only cleartext HTTP, no URL user-info/query/fragment, header validation, bounded timeouts, context-managed cleanup and shared connection protocol.
- Updated registry configuration typing to accept either stdio or HTTP config while retaining the mandatory application-owned policy factory.
- Added negative endpoint-policy tests and a runtime structural-protocol test. Updated package pin from mcp 1.26.0 to 1.30.0; SDK v1 is retained because the current stdio adapter uses v1 APIs. The v1.30.0 maintenance release includes same-origin redirect handling, important because cross-origin redirects can leak custom authorization headers.
- Alternatives: migrate all adapters to SDK v2 immediately (deferred: broad breaking API migration); implement raw HTTP JSON-RPC (rejected: duplicate protocol logic); add official v1 HTTP transport behind the existing structural seam and raise the v1 pin to the redirect-safe maintenance release (selected).
- Security limits: exact hostname allowlisting is not complete SSRF or DNS-rebinding defense; deployment must enforce outbound network policy and validate resolved addresses at egress. Headers are excluded from config repr, but secret resolution and log redaction remain mandatory. OAuth, resource/prompt listing, pagination, progress subscriptions and reconnect supervision are not implemented.
- Changed paths: agent_platform/mcp/http_client.py, agent_platform/mcp/registry.py, tests/test_mcp_http_client.py, docs/MCP_STREAMABLE_HTTP.md, pyproject.toml, IMPLEMENTATION-MATRIX.md, README.md.
- Commits: adapter 1ce51ce5153e278c84772f4b306fa27f1ab70f43; endpoint tests 4ec00438194171b6331731cce96cb7085a524749; documentation ddb951a8f20b13a39743985154b1fc410f5e58e8; SDK pin fa0914a8b65af82d9e96941ae8de0c806ef0e744; registry union 0371757fe56522d0861933278f2d582ee0b8ddff; protocol test c558cdaed32dbd94f8b77bdb1619f704af6700cc; matrix fd6539d4007e6384e38ac7acea826701115bf06c; README c8ba6130db8582bc273c6c14a819f9c8e7106a6f.
- Verification: GitHub writes succeeded. Local pytest, Ruff, mypy, package install, live local HTTP server, redirect regression, secret scan and dependency scan were NOT run. No automated pass count is claimed.
- Public sources checked 2026-12-17: https://github.com/modelcontextprotocol/python-sdk/releases (v1.30.0 maintenance line and v2.2.0 current major); https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md; https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx; CVE-2026-116685 advisory https://osv.dev/vulnerability/GHSA-5h93-6whr-6q8j.
- Compatibility: adapter speaks legacy SDK v1 initialize/session protocol. It does not claim MCP 2026-07-28 stateless request support.
- Benchmark impact: no coding benchmark run; no success-rate, token-cost, latency or provider-parity claims.
- Remaining risks: no end-to-end HTTP server integration, OAuth, DNS-rebinding/egress enforcement, catalog notification invalidation, progress/cancellation forwarding, resources/prompts/pagination, UI or local runtime quality gate. Full application remains incomplete.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


- Follow-up hardening in this session: accepted valid HTTPS endpoints with an omitted path (the root path is valid) and added a regression test. Commits: implementation 9ee98ecd68bd650487a3e05a6d5a2de5115e90c9; test c2bf4cf89fd907dbc75dbeedda376c90dacde6c3. This was source-level review only; tests remain unexecuted.


## Quality-gate record — 2026-12-17 (shared MCP invocation boundary)

- Re-inspected the latest catalog, approval store, registry, README and implementation matrix. The previous catalog validator was not yet connected to a common tool invocation boundary.
- Added `agent_platform/mcp/invocation.py`. The gate revalidates arguments at invocation, checks an operator-owned exact server/tool/risk grant independently of model output, requires an argument-bound single-use approval for non-read tools, and resolves the connection only after local checks. It records bounded outcome metadata through an injected audit sink; audit sink failures warn without rewriting an already-completed tool result.
- Added focused tests for read grant enforcement, invalid schema rejection, no connection resolution on denial, argument substitution rejection, approval requirement and ticket replay prevention.
- Alternatives: embed checks separately in each transport (rejected: inconsistent policy); rely on model tool annotations (rejected: untrusted); central transport-neutral invocation gate with injected grants and connection lookup (selected).
- Changed paths: `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/tests/test_mcp_invocation.py`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `dd84eed74b05df4dc398ddba4e24628d1a610dd6`; tests `1b7d39de69d060366500281ad57a4cbbb9b36783`. Documentation and matrix updated separately.
- Verification: GitHub writes/read-back are the available validation path. Python execution, pytest, Ruff, mypy, package installation, dependency/secret scans and live MCP tests were NOT run. No automated pass count is claimed.
- Remaining risk: this gate is not yet wired to an authenticated web/API approval inbox or durable grant-management UI. Audit remains callback-based rather than transactionally coupled to the approval database. OAuth, modern MCP HTTP transport, full local mock-server acceptance suite and runtime checks remain outstanding.
- Benchmark impact: no coding benchmark run; no success-rate, token, cost or latency claims. This closes a critical policy seam needed before end-to-end MCP integration.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-17 (MCP catalog mutation isolation)

- Re-inspected the latest committed catalog, invocation gate, approval store and regression suite. Adversarial review found a trust-boundary flaw: get() and find() returned shallow copies, leaving nested JSON Schema dictionaries shared with the cache. A caller holding a returned catalog row could mutate the cached validation policy; normalization also retained nested references to caller-owned discovery data.
- Deep-copied untrusted discovery rows on ingestion and made public catalog reads defensive deep copies. Validated arguments are now returned as a deep copy so nested values passed downstream do not alias the model-owned object.
- Added regression tests that mutate a nested schema through a returned catalog row and mutate the original discovery input after registration. Both mutations must leave the authoritative schema unchanged.
- Alternatives: freeze every nested structure (more invasive and awkward for JSON SDK objects); expose immutable wrappers (serialization complexity); deep-copy at trust boundaries (selected: simple, explicit isolation; cost proportional to catalog/argument size).
- Changed paths: agent-platform/agent_platform/mcp/catalog.py and agent-platform/tests/test_mcp_invocation.py.
- Commits: implementation d5d8fc60cac9ebd22abbac9ae81a274a5ce3b877; tests d84862acad2d04867307616cc20c72be3aa7534a. Both writes succeeded. Read-back and commit verification remain to be performed.
- Verification: no local Python runtime is exposed in this session. Pytest, Ruff, mypy, install, dependency/secret scans and smoke tests were NOT run. No automated pass count is claimed.
- Adversarial scope: cache schema mutation and caller-owned input aliasing are covered. This does not defend against a remote MCP server changing tool semantics after discovery; catalog refresh/invalidation and server trust remain separate concerns.
- Benchmark impact: no model/task benchmark run; no accuracy, latency or token savings claimed. This closes a schema-policy mutation path in the pre-invocation security boundary.
- Remaining risks: invocation gate is not wired to authenticated UI/API, audit is not transactional, and modern 2026-07-28 HTTP compatibility, OAuth and end-to-end MCP fixture execution remain incomplete.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-18 (bounded MCP tool invocation)

- Re-inspected the latest registry, catalog, invocation gate, regression tests, README and implementation matrix. The common gate enforced authorization and approval but had no call deadline; a hung remote server could occupy a task indefinitely.
- Added a configurable positive tool_timeout_seconds (default 60 seconds) to MCPInvocationGate. Calls run under asyncio.wait_for; timeout cancels the in-flight awaitable, records a bounded timed_out outcome, and propagates TimeoutError. Caller cancellation remains distinct and propagates as cancellation.
- Added a regression test with a deliberately stalled tool that asserts timeout, cancellation delivery to the tool coroutine and audit outcome.
- Alternatives: no deadline (rejected: unbounded task occupancy); timeout only at HTTP transport (rejected: misses stdio and local/custom servers); shared dispatch-level deadline (selected: transport-neutral and applies uniformly).
- Adversarial review: approval is consumed before external invocation, so a timeout is an ambiguous external outcome. The gate deliberately does not retry; an operator must inspect server state before preparing a fresh approval. Cancellation cannot guarantee a remote server did not complete a side effect. This remains a key limitation for non-idempotent writes.
- Changed paths: agent-platform/agent_platform/mcp/invocation.py, agent-platform/tests/test_mcp_invocation.py.
- Commits: implementation 64baa01c0c4bc6e9dec07c583922f262ac1b6b7e; regression test ac5ea42fef14aad03b88150987c4c2e2a9a674fa.
- Verification: GitHub writes succeeded. Read-back verification and local execution are pending; this connector exposes no Python runtime. Pytest, Ruff, mypy, package install, dependency/secret scans and live MCP smoke tests were NOT run. No test pass count is claimed.
- Benchmark impact: no model/task benchmark run; no accuracy, latency or token-cost claim. This adds a bounded failure mode to the shared invocation path and makes timeout/cancellation behavior testable.
- Remaining risks: remote completion after timeout remains ambiguous; no idempotency key contract exists for arbitrary MCP servers. Durable audit, authenticated approval UI/CSRF, MCP 2026-07-28 transport, OAuth and the full acceptance suite remain outstanding.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-18 (authenticated MCP operator identity regression)

- Inspected the current invocation gate, its tests, README and implementation matrix. The gate now accepts an opaque operator credential and resolves it through an injected trusted authenticator; grant checks and approval tickets use only the canonical authenticated subject. This prevents callers from choosing an arbitrary operator ID in request data.
- Added two regressions: rejected authentication must stop before grant lookup or connection resolution; a successful signed-session credential must pass only the canonical subject to the grant checker.
- Alternatives: accept operator IDs from API payloads (rejected: confused-deputy/identity spoofing); embed one web framework's session code in MCP dispatch (rejected: coupling); require an injected trusted identity resolver and keep the gate framework-neutral (selected).
- Changed path: `agent-platform/tests/test_mcp_invocation.py`. Commit: `0a2c1b9b47749ca80b23cec6f5d1dc4dde60a0a9`.
- Verification: GitHub update succeeded. Runtime unavailable in this connector; pytest, Ruff, mypy, install, security scans and smoke tests were NOT run. No test pass count is claimed. Read-back verification is pending.
- Security review: authentication failure precedes grants and connection lookup. The application must still supply a resolver that validates signed, unexpired sessions/tokens and protects its approval endpoints with CSRF/origin controls. This is not itself an authenticated web API.
- Benchmark impact: no benchmark run; no task success, token, latency or model-parity claims. The regression protects a core authorization invariant.
- Next milestone: execute the MCP security suite locally and build the authenticated approval inbox/API before enabling browser-facing consequential tools. Continue provider protocol contracts after the approval boundary.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-18 (MCP approval invalidation on catalog change)

- Re-inspected the latest invocation gate, approval store, catalog, tests, README and implementation matrix. The existing approval ticket was bound to operator, server, tool and arguments, but a rediscovery could change the tool schema, description or operator-owned risk classification while leaving the old ticket usable. This creates a stale-consent window when server behavior or policy changes.
- Added a deterministic catalog fingerprint API. The fingerprint covers the normalized, sorted discovered catalog and operator risk labels. SQLite approvals now persist that fingerprint with a backward-compatible schema migration. The invocation gate includes it when issuing and consuming approvals; a mismatch fails closed. Existing legacy rows migrate with NULL and cannot satisfy a new gated invocation.
- Added a regression test: approve a write, rediscover the catalog with changed tool metadata, then verify the old approval is rejected and the external tool is not called.
- Alternatives: bind only to arguments (rejected: stale tool semantics); bind to tool schema only (rejected: misses operator risk-policy and metadata changes); bind to the normalized catalog and risk policy digest (selected: deterministic invalidation across any rediscovery change). A per-tool fingerprint could reduce invalidations but risks missing cross-tool policy dependencies; whole-catalog invalidation is intentionally conservative.
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/agent_platform/mcp/approval_store.py`, `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/tests/test_mcp_invocation.py`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: catalog `28dce2977b16af2f7d073a7c82f846a23ae28171`; approval store `5d99229e60355d73f5cf723b9c6770fcfcc742e4`; gate `45805bc930648657327f76f84d8fd57a21af5965`; regression test `0a9285568216061583650ad770a51bd01bd6382b`. Documentation commits follow.
- Verification: GitHub connector writes succeeded. No local checkout/Python execution environment is available in this run; pytest, Ruff, mypy, package installation, migration execution, security scans and smoke tests were NOT run. No automated pass count is claimed.
- Adversarial review: stale approvals are rejected if any catalog field or risk override changes. Approval is still consumed before the remote call; timeout/cancellation can leave an ambiguous external outcome and the gate correctly does not retry. A malicious server can change behavior without changing its advertised catalog; this cannot be prevented by a client-side fingerprint alone.
- Benchmark impact: no benchmark executed and no task-success/token/latency claims. This closes a stale-consent class in the MCP authorization boundary.
- Remaining risks: SQLite migration and regression test require local execution; the approval UI/API is still not authenticated or browser-integrated, audit is not transactional, and MCP 2026-07-28 transport/OAuth and end-to-end acceptance tests remain incomplete. GitHub MCP access is not configured.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-18 (concurrent approval replay regression)

- Re-inspected the current MCP invocation gate, SQLite approval store, existing approval tests and implementation matrix. The store uses BEGIN IMMEDIATE and conditional state transitions, but its single-use guarantee had only sequential test coverage.
- Added a concurrency regression test that races eight independent SQLite connections against one approved write ticket. The required invariant is exactly one successful consume and seven denials.
- Alternatives: rely on code inspection alone (rejected: does not exercise SQLite transaction contention); serialize calls in the test (rejected: masks races); use concurrent threads with independent store connections and a barrier (selected: exercises the actual durable-store boundary).
- Adversarial cases: concurrent replay, process-level connection independence, one-time authorization. The test does not establish remote-side-effect exactly-once semantics: timeout after a remote server commits remains ambiguous, and the gate intentionally does not retry.
- Changed path: agent-platform/tests/test_mcp_invocation.py.
- Commit: fad5169e2f468ff89e013949f82fa7b622878294. GitHub write succeeded; verification read-back is pending.
- Verification: repository connector can write/read GitHub content but does not provide a local Python runtime. Pytest, Ruff, mypy, package install, dependency/secret scans and smoke tests were NOT run. No pass count is claimed.
- Benchmark impact: no model/task benchmark run; no accuracy, token, cost or latency claims. This adds a deterministic security regression for the approval replay invariant.
- Remaining risks: no authenticated approval UI/API or CSRF protection, transactional audit/outbox, MCP 2026-07-28 transport/OAuth, local mock-server acceptance suite, or runtime quality gate. GitHub MCP credentials/server are not configured.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-18 (explicit MCP HTTP protocol-version guard)

- Re-inspected the live HTTP adapter, its endpoint tests, README, and status ledger. The adapter is built on the pinned Python SDK v1 ClientSession + initialize() flow. The current public MCP specification revision 2026-07-28 removes that handshake and protocol-level sessions. Leaving this implicit risked users believing a URL connection meant protocol compatibility.
- Added an explicit protocol_version field to MCPHTTPServerConfig, defaulting to the SDK v1 protocol version 2025-11-25. Endpoint validation now fails closed for any other version, including 2026-07-28, before transport startup. Exported the supported version constant for callers and tests.
- Added regression tests asserting the declared legacy version and rejection of the new stateless version. Updated README limitations to distinguish supported legacy behavior from unimplemented current protocol behavior.
- Alternatives: silently accept any configured version (rejected: false compatibility claim); infer version from endpoint response while retaining SDK v1 semantics (rejected: SDK handshake and request semantics are incompatible); explicit version gate until a separate stateless transport adapter is implemented (selected).
- Security/recovery: this is a compatibility guard, not protocol negotiation. It prevents accidental misconfiguration but does not add DNS pinning, OAuth, modern header routing, MRTR, subscription streams or stateless cancellation. Existing exact-host/HTTPS/loopback checks remain unchanged.
- Changed paths: agent-platform/agent_platform/mcp/http_client.py, agent-platform/tests/test_mcp_http_client.py, agent-platform/README.md.
- Commits: implementation dc8abd1127d8d34da574bcfc276d55bccd38301e; tests 2eb36dd6f11e456b4341e8b41979465e7ae41bf3; README 51d7144c0549eecbeaacd344ac70fb32edc18c17.
- Verification: GitHub write calls succeeded. Read-back of all three changed files and blob-SHA verification still required. Local pytest, Ruff, mypy, package install, dependency/secret scans and smoke tests were NOT run; no runtime pass count is claimed.
- Benchmark impact: no benchmark run; no accuracy, token, or latency claim. This prevents false-positive protocol support reporting in the compatibility matrix.
- Next milestone: implement a separate 2026-07-28 stateless Streamable HTTP adapter and mock contract server, retaining the v1 adapter for older servers; then test POST JSON and request-scoped SSE, required headers, cancellation-by-stream-close, and version mismatch errors.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-18 (experimental stateless MCP HTTP slice)

- Re-inspected the current status ledger, README, implementation matrix, legacy HTTP adapter, transport protocol, package metadata and latest MCP transport specification before editing.
- Added `agent_platform/mcp/stateless_http.py` as a separate HTTPX-based implementation of the 2026-07-28 stateless request envelope. It sends independent POST requests, carries protocol/client metadata in `params._meta`, sends the required protocol/method headers and derives `Mcp-Name` for tool calls, resource reads and prompt retrieval. It parses JSON or request-scoped SSE final responses, validates JSON-RPC IDs/results, and follows tools/list cursors with loop/page guards. The old SDK-v1 adapter is unchanged.
- Added mock-transport tests for request envelope/header shape, JSON, request-scoped SSE, cursor pagination, endpoint policy, response ID mismatch, malformed SSE and invalid tool arguments. Added a direct HTTPX pin and documented scope/limitations.
- Alternatives: migrate SDK v1 wholesale (rejected: breaks existing stdio/session adapter and increases migration blast radius); label SDK v1 as modern (rejected: protocol semantics are incompatible); isolate the stateless transport behind a distinct implementation and retain v1 compatibility (selected).
- Public specification checked this run: MCP 2026-07-28 Streamable HTTP requires per-request POST, both JSON and event-stream in Accept, protocol metadata in params._meta, and MCP-Protocol-Version/Mcp-Method headers; Mcp-Name is required for tools/call, resources/read and prompts/get. Source: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx. The July 28, 2026 release announcement describes stateless core and MRTR: https://blog.modelcontextprotocol.io/posts/2026-07-28/.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/pyproject.toml`, `agent-platform/docs/MCP_STATELESS_HTTP.md`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: transport `0d3f76fd151a71ea1aba79ed87de4539d7168637`; request metadata/header correction `e09e4876b65efd772222d7d6e7822a8743f12e50`; tests `5ddd95cddb439839c9692132f38bfe3bcf19048a`; metadata test correction `e166b346607a50de3f71971a86bec62e2d9d2b2a`; HTTPX dependency `06efe40e658a831330f9326cf91857af567d280a`; documentation `dd6f7bc78fdd81cb611bd9dc110596943a707c02`; README `c73c9f63354579d842dbbd1e580ea4fa0cb83916`; matrix `11e9e09df0c71f6c0c3ae37ceecf6e7cde20887d`; import cleanup `478e5dcf773eee740dea107bcf5a795833472a4e`.
- Verification: GitHub writes completed. No local Python runtime is exposed through the repository connector. Pytest, Ruff, mypy, package install, live local MCP server smoke test, dependency/secret scan and egress checks were NOT run; no automated pass count is claimed.
- Important implementation limits: the stateless transport is not wired into the registry; it currently supports only tools/list and tools/call; it buffers SSE instead of delivering live progress; it does not yet implement MRTR, server/discover negotiation, subscriptions, resources/prompts, x-mcp-header extraction/Base64 sentinel encoding, OAuth, structured HTTP error negotiation or transport cancellation callbacks. It explicitly rejects non-ASCII/control characters in Mcp-Name rather than silently corrupting them. Endpoint hostname allowlisting does not prevent DNS rebinding; enforce resolved-address egress policy outside this adapter.
- Adversarial review: redirects are disabled; credentials are excluded from config repr; untrusted JSON-RPC result IDs and shapes are checked; repeated cursors and excessive pages fail closed. External side-effect retry/idempotency is not addressed by transport.
- Benchmark impact: no general or Linux kernel benchmark run; no model accuracy, cost, latency or token reduction claims. This slice establishes an isolated modern transport contract for future integration.
- Next: fix the remaining protocol gaps (including x-mcp-header validation/encoding and negotiation), wire the adapter into the registry via an explicit config discriminator, then add an executable local mock server integration and cancellation/timeout/disconnect acceptance tests. Do not enable UI-facing writes before authenticated approvals/CSRF and durable audit are complete.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-19 (HTTP credential header redaction)

- Re-inspected the current diagnostic sanitizer, its regression tests, provider capability contract, MCP invocation gate, and latest status ledger before editing.
- Added bounded pattern redaction for HTTP Basic and Proxy-Authorization credentials, Cookie/Set-Cookie values, and common X-API-Key / X-Goog-API-Key headers. Corrected regex escaping and fetched the committed source again to verify the patterns contain actual regex boundaries rather than literal backslashes.
- Added six parameterized regression cases covering Authorization, Proxy-Authorization, Cookie, Set-Cookie, X-API-Key and x-goog-api-key.
- Alternatives: strip every HTTP header-looking substring (rejected: destroys useful error context); rely on JSON key-name filtering alone (rejected: raw error text often embeds header lines); add narrowly targeted header-pattern redaction (selected). This is defense-in-depth; callers must not pass raw request/response headers into diagnostic metadata.
- Changed paths: agent-platform/agent_platform/diagnostics/traces.py, agent-platform/tests/test_diagnostic_traces.py.
- Commits: sanitizer 5ee83070d5c0b02d61bd783f355ba027a002d049; regex escaping correction 8d745a221afe422b190dfa12f9df738834104b20; tests 4940d4fd8e1fa5edf59ac0f94836e1fe445b0e1f. Source and tests were fetched after commit; blob SHAs verified.
- Verification: GitHub writes and read-back succeeded. Python tests, Ruff, mypy, package install, dependency/secret scans and smoke tests were NOT run because this connector session has no repository execution runtime. No test pass count is claimed.
- Adversarial limits: arbitrary proprietary credentials, encoded/split secrets, multi-line headers, and secrets in unbounded structured payloads cannot be reliably detected by these patterns. Keep traces metadata-only and redact before persistence.
- Benchmark impact: no coding benchmark executed; no accuracy, latency or token-cost claim. This closes additional known diagnostic leakage cases only.
- Next milestone: add mocked provider protocol contract tests (tool-call IDs, multiple calls, malformed/truncated arguments, result association, streaming assembly and continuation) and connect them to deterministic failure classification. Keep MCP approval remediation ahead of UI-facing consequential actions.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-19 (stateless MCP header injection boundary)

- Re-inspected the current 2026-07-28 stateless HTTP transport and its mock-transport tests. The public request method accepted caller-supplied `extra_headers` after constructing required routing headers; checking only the prefix and key CR/LF allowed a direct caller to supply CR/LF in a value or case-variant duplicates.
- Restricted supplemental headers to valid `Mcp-Param-*` field names, visible-ASCII/tab values (the schema extraction path applies MCP Base64-sentinel encoding), and case-insensitive uniqueness against already-present headers. Reserved fields such as Authorization, Host, Content-Length, Mcp-Method and Mcp-Name cannot be overridden through this parameter.
- Added negative regression coverage for CR/LF value injection, attempts to inject Authorization, and case-insensitive duplicate parameter headers.
- Alternatives: trust all callers to use schema extraction (rejected: request() is public and directly callable); permit any header with a prefix (rejected: values and duplicates remain attack surface); enforce strict field/value constraints at the transport boundary (selected).
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`.
- Commits: transport `509ddeab2836f3159a1bda3d7e9ac9ec6f0f48b3`; regression test `f31151848e58c674e179e8ed19e1bde90b58b6c4`. Both files were fetched after commit and their current blob SHAs verified.
- Verification: GitHub write/read-back succeeded. No local Python runtime is available through this repository connector. Pytest, Ruff, mypy, package installation, dependency/secret scans and live MCP smoke tests were NOT run. No runtime pass count is claimed.
- Remaining risks: this transport remains an isolated experimental adapter, not wired into the registry; OAuth, server/discover negotiation, MRTR, subscriptions, authenticated approval UI and durable audit remain incomplete. Strict ASCII rejects caller-provided Unicode header values unless they are first encoded through the schema annotation path. A transport timeout/cancel after a remote write still has an ambiguous completion outcome; no automatic retry is introduced.
- Benchmark impact: no model or repository-task benchmark run; no accuracy, latency or token-cost claim. This closes a header-injection/override path at the MCP transport boundary.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (stateless MCP discovery contract)

- Re-inspected the latest repository commits, stateless HTTP transport, header-parameter validator, focused transport tests, implementation matrix and prior status record. The 2026-07-28 adapter could send requests without first exposing the server's protocol/capability advertisement; callers therefore had no explicit discovery contract before choosing a version.
- Added `StatelessMCPHTTPConnection.discover()`. It calls `server/discover` through the same per-request stateless envelope and validates a non-empty duplicate-free supported-version list, object-valued capabilities and server identity, non-negative integer `ttlMs`, and `cacheScope` in {public, private}. It returns the validated document without silently downgrading or claiming negotiation is complete.
- Added three contract tests: successful discovery and request metadata, missing cache metadata, and duplicate advertised versions. Updated the transport guide and implementation matrix.
- Alternatives: infer protocol support from a successful tools/list (rejected: no explicit version/capability evidence); trust arbitrary discovery payloads (rejected: malformed cache/version metadata can poison routing); validate and return the discovery contract while leaving version selection to the registry (selected: clear boundary, no implicit downgrade).
- Adversarial review: invalid and duplicate version identifiers fail closed; bool is rejected as an integer TTL; negative TTL and unknown cache scope fail. Discovery is not authentication, cache persistence or negotiation; malicious servers remain untrusted. No automatic retry or downgrade is introduced.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/docs/MCP_STATELESS_HTTP.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `50c895bba40319643d306897429149bfe12178b3`; tests `2d92a51e80fc285485a27727947a8fe5e9da6857`; docs and matrix committed separately in this run. Source and tests were fetched after the implementation/test commits; returned blob SHAs verified.
- Verification: GitHub writes and source/test read-back succeeded. No local Python execution environment is exposed by this connector. Pytest, Ruff, mypy, package installation, migration, dependency/secret scans and live-server smoke tests were NOT run; no runtime pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task success, model accuracy, token, cost or latency claims. This adds protocol discovery coverage, not an end-to-end coding capability.
- Remaining risks: version intersection/negotiation is not wired into the registry; the transport remains experimental and isolated. MRTR, subscriptions, resources/prompts, OAuth, cache persistence/invalidation, registry lifecycle, authenticated approval UI and local mock-server acceptance suite remain incomplete. `resultType: input_required` is not handled yet.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (MCP discovery wire compatibility)

- Re-inspected the current stateless HTTP adapter, focused tests, discovery documentation, implementation matrix, and prior status before editing.
- Cross-checked the official MCP 2026-07-28 discovery schema. The implementation used the wrong wire name `supportedProtocolVersions` instead of `supportedVersions`, and incorrectly expected `serverInfo` at the top level instead of `_meta.io.modelcontextprotocol/serverInfo`. Corrected both the parser and fixtures. Also corrected a second conformance issue: serverInfo is SHOULD-level metadata and therefore optional; malformed metadata is rejected, but omission is accepted.
- Added a regression test for discovery responses that omit optional serverInfo. Existing tests cover correct metadata, duplicate/invalid versions, and missing cache metadata.
- Alternatives: retain the private field aliases (rejected: incompatible with the published wire format); accept both forms (rejected: perpetuates ambiguity and can hide broken servers); parse the normative wire names and respect optionality (selected).
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/docs/MCP_STATELESS_HTTP.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: source `ccce57577fee98058ac555db36087f397db36171`, tests `f6e3bf71c68ce99190ffd322fdce93c4079ede09`, docs `9a5e6429ac7928e8b847d3ea38d9154d9d2fac2a`, matrix `06cdb0822b12c188b13b5fed1bd7a94d0ba09946`, terminology correction `149e87b32e3d4e913960b49072d26414b14af97b` and docs correction `dc608230b38e3ceacf9cb17e31ce9ba3efc6215d`. Additional optional-metadata refinement commits follow in this record.
- Verification: GitHub updates and read-back succeeded. Runtime pytest, Ruff, mypy, package installation, security scans and live-server interoperability were not run; no automated pass count is claimed.
- Benchmark impact: no coding benchmark run; no model accuracy, latency, token or cost claims. This repairs an interoperability blocker in the experimental MCP 2026-07-28 discovery path.
- Remaining risks: discovery is still not wired into registry negotiation; mutual-version selection/retry, Multi Round-Trip Requests, resource/prompt support, subscriptions, OAuth, authenticated approval UI, durable auditing and end-to-end MCP acceptance tests remain outstanding. No GitHub MCP server credentials are configured.
- Public sources checked 2026-12-19: official discovery schema https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/discover.mdx and version negotiation https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/versioning.mdx. The published DiscoverResult uses `supportedVersions`; server identity is under `_meta` and is SHOULD-level metadata.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (registry-owned stateless MCP negotiation)

- Re-inspected the README, matrix, registry, stateless transport, invocation gate and tests. Stateless config was accepted, but the registry called tools/list without running the connection's negotiate_protocol hook.
- Registry startup now awaits the optional hook before tool discovery and rejects an empty/non-string selected version. Legacy SDK connections retain their SDK-managed handshake. Negotiation failure follows existing cleanup and FAILED-state behavior.
- Added regression tests for negotiation-before-list and cleanup after negotiation failure.
- Alternatives: force legacy connections to add a no-op hook (rejected); hide negotiation inside list_tools (rejected); optional explicit lifecycle hook (selected).
- Security/recovery: no downgrade; failed negotiation is fail-closed. Discovery does not authenticate the server; application factory still owns endpoint/command policy.
- Changed paths: agent-platform/agent_platform/mcp/registry.py, agent-platform/tests/test_mcp_registry.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/README.md.
- Commits: registry 9a54c6673166e655dad14548be75eeaf7711cc26; tests 35b730c45345b84a8cd0c31ca093817774c2c8a2; matrix 377bcdcc005f4160e1b344fbbad7fdff66f6108c; README af94c0b3181981dfdf3c3f1fd453b42ecee01433.
- Verification: GitHub writes succeeded. Local pytest, Ruff, mypy, package install, live MCP smoke tests, dependency/secret scans and egress tests were not run; no runtime pass count is claimed. Source/test read-back is being verified separately.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no accuracy, token, cost or latency claims.
- Next: implement an application-owned stateless manager/factory with DNS-resolved egress policy, then run mock HTTP MCP tests for discovery, JSON/SSE, timeout, cancellation and reconnect.
- No hosted CI; curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-19 (bounded stateless HTTP JSON responses)

- Re-inspected the latest stateless Streamable HTTP adapter, its tests, package metadata and current MCP specification before editing.
- Closed a response-size asymmetry: request-scoped SSE events were bounded, but JSON responses used an unbounded `aread()`. The adapter now streams JSON bytes into a bounded buffer, rejects oversized bodies even when Content-Length is absent or dishonest, and converts malformed UTF-8/JSON into a bounded protocol error.
- Added configurable `max_response_bytes` (default 1 MiB, hard maximum 16 MiB) with strict type/range validation; booleans are rejected despite Python's bool/int relationship.
- Added tests for chunked oversized JSON without Content-Length and invalid size configuration.
- Alternatives: trust Content-Length (rejected: absent/incorrect lengths bypass limits); read whole body then inspect size (rejected: memory already consumed); incrementally consume bounded chunks (selected). This keeps JSON and SSE response memory limits aligned.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`.
- Commits: implementation `4705f9c8dc3dd756b2f7d494446020f24da02bff`; regression tests `2a3a5b3a7bd7039af21606c49c416a2483500990`. Both file blobs were fetched after commit and match the returned GitHub blob IDs; both commit records were fetched and verified.
- Verification: repository write/read-back and commit metadata checks succeeded. Pytest, Ruff, mypy, dependency/secret scans and local HTTP-server smoke tests were NOT run because this connector session has no repository runtime. No test pass count is claimed.
- Adversarial cases: absent Content-Length, false/oversized declared length, chunked body growth, malformed JSON, invalid UTF-8 and invalid configuration types/ranges. Existing SSE per-event bound remains in place.
- Benchmark impact: no coding benchmark executed; no model accuracy, latency or token-efficiency claim. This bounds memory consumption against malicious or compromised MCP servers.
- Remaining risks: cumulative multi-page tool catalogs and nested tool result structures need separate aggregate limits; DNS rebinding/egress policy, OAuth, subscriptions, full MCP manager, web UI and live GitHub integration remain outstanding. The SDK remains pinned to v1.30.0; the official Python SDK now has stable v2.3.0, so migration should be isolated and contract-tested rather than silently upgrading.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (bounded deterministic MCP catalog cache)

- Re-inspected the latest stateless transport, registry, catalog cache and repository status before selecting this slice. The existing catalog cache validated JSON Schema and computed deterministic fingerprints, but had no count or serialized-size budgets. A server could therefore advertise a huge number of individually valid tools or oversized schemas and consume memory/context before task-scoped selection.
- Extended `CatalogCache` with strict configuration limits: 256 tools by default (hard maximum 10,000), 2 MiB aggregate serialized catalog (hard maximum 16 MiB), and 128 KiB per tool (hard maximum 1 MiB). Invalid booleans, floats, zero and negative values fail closed. Existing deterministic sorting, schema validation, risk overrides and detached reads remain intact.
- Added regression tests for stable ordering/fingerprints, capability-change invalidation, count overflow, per-tool and aggregate byte overflow, invalid configuration, duplicate names, malformed JSON Schema, and defensive-copy behavior.
- Alternatives: rely only on per-response HTTP byte bounds (rejected: multiple pages and cache aggregation can exceed the request bound); limit only tool count (rejected: one enormous schema can still exhaust memory/context); enforce count, per-tool and aggregate serialized budgets before cache persistence (selected).
- Adversarial cases: malicious tool descriptions/schemas, duplicate names, invalid schema shapes, cache poisoning through mutated returned objects, and bool-as-int config values. This cache is not an authorization boundary; operator risk overrides and invocation approval remain separate.
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_catalog_bounds.py`.
- Commits: catalog implementation `5fca3684e112b0b3b9a9c1c9f43f8e3e734cb735`; regression tests `87c96f837d5c543a68b2ff70ae916a29a004068e`.
- Verification: GitHub file writes completed. Source and test read-back, commit metadata and blob SHA verification remain to be completed in this run. No local Python runtime is available through the repository connector; pytest, Ruff, mypy, package install, dependency/secret scans and integration smoke tests were NOT run. No test pass count is claimed.
- Benchmark impact: no coding or Linux kernel benchmark executed; no accuracy, token, latency or cost claims. The catalog budget is a deterministic guardrail for context and memory usage, not a measured token reduction.
- Remaining risks: `CatalogCache` is not yet wired into stateless transport discovery/listing in this slice; transport-level page count is bounded but aggregate schema storage is now independently bounded when callers use the cache. DNS-resolved egress policy, OAuth, full registry lifecycle, live progress, cancellation, GitHub MCP server integration, UI and runtime acceptance tests remain outstanding.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (bounded stateless MCP catalog pagination)

- Re-inspected the current main branch, MCP registry, stateless HTTP adapter, catalog cache, focused transport tests and package metadata. The registry already applies bounded cache limits after discovery, but the stateless adapter accumulated every page into a Python list before the cache saw it. A server could therefore return many small pages and bypass the cache's aggregate memory budget during discovery.
- Updated `StatelessMCPHTTPConnection.list_tools` with independent local limits: page size (default 100, hard maximum 256), tool count (default 256), page count (default 100), aggregate serialized catalog bytes (default 2 MiB), individual tool bytes (default 128 KiB), and cursor length (4 KiB). Limits are checked as each page/tool arrives, before adding it to the aggregate list. Repeated cursors remain rejected.
- Important protocol correction: MCP pagination uses an opaque cursor; it does not define a server page-size parameter. The client therefore does not send a non-standard `limit` parameter. It checks that the returned page does not exceed its configured local bound.
- Added regression tests for oversized pages, aggregate tool count, aggregate byte budget, page-count exhaustion and oversized cursors. Existing pagination, repeated-cursor, timeout and cancellation tests remain in the same focused file.
- Alternatives: rely on response-size cap alone (rejected: aggregate many-page response can exceed memory budget); truncate catalog (rejected: silently hides capabilities and makes tool selection unsafe); fail closed on the first violated aggregate budget (selected).
- Security/recovery: bounds apply before cache insertion; no partial catalog is returned on failure. A server can still consume up to the bounded response limit for each request; request deadline and response byte caps remain necessary. The catalog is untrusted and operator permission/approval remains a separate dispatch concern.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/STATUS.md`.
- Commits: implementation `30ef7d6f6753fde3347a1fe61405ab80c7925fe7`; regression tests `f1f9633a91b5ddc5c90c2746b8a8c337acf95691`; status update pending. Implementation and test writes were accepted by GitHub; read-back verification is pending.
- Current public-spec review: official MCP 2026-07-28 Streamable HTTP is stateless POST with request-scoped JSON/SSE, no protocol session or GET stream endpoint. Server MUST validate Origin; localhost servers SHOULD bind to loopback. The official MCP servers v2.9.0 release dated 2026-12-18 fixes filesystem server through 2.4.3 and Git server 2026.11.4 through 2026.12.11. Integration examples should pin filesystem 2.5.0 and mcp-server-git 2026.12.18. Sources: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx and https://github.com/modelcontextprotocol/servers/releases.
- Verification: GitHub write operations succeeded. No local checkout/runtime was exposed by this connector; pytest, Ruff, mypy, package install, dependency/secret scans and Docker smoke tests were NOT run. No automated pass count is claimed.
- Benchmark impact: no benchmark run; no task success, token-cost or latency improvement claimed. This closes an aggregate discovery memory-bound gap and adds five focused failure-path tests.
- Remaining risks: DNS rebinding/SSRF protection and resolved-IP pinning are not yet established by this change; approval UI, real GitHub MCP connection, complete acceptance suite, web app, Docker install and VS Code extension remain incomplete. Current SDK v1 adapter remains separate from the stateless 2026-07-28 adapter; no broad compatibility claim.
- No hosted CI added. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

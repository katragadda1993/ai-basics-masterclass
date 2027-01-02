# Implementation matrix

Status meanings: implemented means source exists; tested means tests have actually run in a supported environment; experimental means partial behavior without release guarantees; planned means not implemented.

| Capability | Status | Evidence / limitation |
|---|---|---|
| Python package metadata | implemented | Direct dependencies pinned; official MCP Python SDK v1.30.1 maintenance release applied; no transitive lockfile yet |
| MCP stdio subprocess client | experimental | Official SDK adapter; allowlisted command, bounded argv, timeout, workspace cwd containment and empty child environment. Real-process discovery/call/disconnect/reconnect plus cancellation-and-reuse acceptance tests authored in `tests/test_mcp_stdio_e2e.py`; runtime execution pending |
| MCP Streamable HTTP client | experimental | Official SDK v1 transport; literal IP destinations only, exact host allowlist, HTTPS except literal loopback, URL credential/query/fragment rejection, bounded timeouts. DNS-name endpoints fail closed because this adapter has no enforced connection-time pinning hook; use the separate stateless adapter with trusted egress proxy for remote DNS names |
| SQLite MCP server configuration | implemented; runtime pending | Secret-free typed stdio config CRUD with bounded arguments, enable flag and per-tool risk overrides; app exposes `app.state.mcp_config_store`. HTTP/OAuth credentials and environment secret references are intentionally not persisted. Tests: `tests/test_mcp_config_store.py` and app composition regression; runtime execution pending |
| MCP server lifecycle registry | experimental | Injectable policy-enforcing factory; stdio and HTTP config union; stateless connections negotiated before tool discovery; no durable config or reconnect supervisor |
| Privacy-safe diagnostic trace schema | implemented | Bounded recursive redaction in the primary schema; secondary trace serializer now redacts every free-form field and validates optional metadata; regression tests authored, not runtime-verified |
| Diagnostic failure classification | implemented | Stable error-code precedence; tests authored, not runtime-verified |
| MCP raw catalog preflight | implemented; runtime pending | Iterative bounds on raw dict inputs reject excessive depth, node count, string payloads and non-finite values before deepcopy/JSON encoding; Pydantic SDK models are normalized then preflighted. Five negative regressions authored; runtime not executed. |
| MCP catalog cache | implemented | Deterministic content digest; schema normalization and deep-copy isolation; SDK-v2 probe bounds untrusted schema depth/node count before recursive JSON Schema validation |
| SDK v2 argument graph validation | implemented; runtime pending | Active DFS-path cycle detection accepts shared acyclic dict/list/tuple references while rejecting direct, indirect and tuple/list cycles; tests in `tests/test_mcp_sdk_v2_compat.py` authored, not executed |
| Approval-ticket invocation across backend restart | implemented; runtime pending | New integration regression uses both real SQLite stores and asserts an already-approved write is denied after catalog backend reconstruction with zero transport calls; test file `tests/test_mcp_approval_restart_integration.py`. Runtime execution pending. |
| FastAPI application durable catalog composition | implemented; runtime pending | App factory constructs SQLite-backed CatalogCache on the shared database and exposes it via app.state; explicit argument or AGENT_PLATFORM_CATALOG_DEPLOYMENT_EPOCH configures one shared epoch across workers. Same-deployment/new-deployment/environment-fallback regression tests authored, not run |
| Durable MCP catalog generation | implemented; runtime pending | Optional SQLite-backed generation store persists per-server digest/revision and increments a shared epoch on backend initialization. Restart invalidates prior approval fingerprints; workers reject stale local catalog content until rediscovery. Regression tests in `tests/test_mcp_catalog_persistence.py`; runtime not executed. |
| MCP approval invalidation after catalog rollback | implemented; runtime pending | Approval policy fingerprints combine deterministic catalog content with a monotonic per-server generation. An A→B→A refresh cannot resurrect a ticket issued against the first A; identical refreshes do not advance the generation. Regression in `tests/test_mcp_catalog_revision_approval.py`; runtime not executed |
| MCP connection lookup failure auditing | implemented | Transport factory/registry lookup now executes inside the guarded dispatch region; regression test asserts failed outcome, unknown write side-effect status and consumed approval. Runtime execution pending |
| MCP dispatch audit outage semantics | implemented; runtime pending | Pre-dispatch write authorization remains fail-closed. If a post-dispatch completion audit fails after a remote success, the gate warns and preserves the successful result so callers do not mistake a completed side effect for a failed call and retry it; consumed approval remains non-replayable. Durable transactional audit/outbox remains outstanding. Regression: `tests/test_mcp_invocation.py::test_completed_write_result_survives_completion_audit_outage`. |
| MCP JSON Schema validation | implemented | Validation before dispatch; schema and argument isolation |
| MCP destructive annotation risk floor | implemented | Server-supplied `destructiveHint=true` raises minimum tool risk to consequential even if an operator override says read; `readOnlyHint` never lowers configured risk. Regression tests authored; runtime execution pending |
| MCP read/write grants | experimental | Exact server/tool/risk grants; tools default to write |
| MCP grant callback typing | implemented | GrantCheck is typed as untrusted object; runtime remains fail-closed on literal True only; truthy non-boolean regression exists in test_mcp_grant_revocation.py |
| MCP grant revalidation at scheduled transport dispatch | implemented | Grant is rechecked inside the coroutine scheduled by `asyncio.wait_for`, after connection lookup and immediately before entering the transport coroutine; regression covers revocation during lookup and preserves remote `PermissionError` as a transport failure. Tests authored, runtime pending |
| MCP invocation timeout configuration | implemented | Constructor rejects booleans, non-numeric, non-finite, non-positive and over-300-second deadlines; timeout and cancellation remain audited; regression tests authored, not runtime-verified |

| Bounded approval argument hashing | implemented | The SQLite approval boundary rejects non-object/non-JSON values, non-string nested keys, depth >64, >20,000 nodes and payloads >256 KiB before hashing; regression tests authored, runtime execution pending |
| Bounded operator approval inbox query | implemented | SQLite query applies operator/state/expiry filters and a validated 1–500 row cap with deterministic expiry ordering; composite `idx_approvals_inbox(operator_id,state,expires,id)` supports the keyset access path; EXPLAIN regression authored, runtime execution pending |
| Durable approvals | experimental | SQLite WAL; identity, argument, catalog-fingerprint binding; expiry and single use; timestamp default recursion fixed, regression added but runtime unverified |
| Approval invalidation against live MCP catalog changes | implemented | Regression tests cover catalog mutation during async write-intent audit and during approval preparation; both require stale approval rejection and zero transport calls. Runtime execution pending |
| Credential-free GitHub-shaped MCP fixture | implemented | Local fixture only; not official GitHub integration |
| Transport-neutral MCP connection contracts | implemented | Structural interfaces for connection, manager and factory |
| MCP request-scoped SSE progress validation | implemented | Per-request token correlation; durable task/UI progress remains planned |
| MCP resource/prompt listing, subscriptions and reconnect supervisor | planned | Not implemented |
| MCP OAuth flow | planned | Secret-backed static headers only; OAuth lifecycle not implemented |
| MCP 2026-07-28 stateless HTTP protocol | experimental | Separate HTTPX adapter; MRTR, subscriptions, OAuth, DNS pinning and end-to-end tests remain incomplete |
| Authenticated approval inbox / CSRF | planned | No browser-facing consequential invocation |
| Provider capability profile | implemented | Tri-state evidence and deterministic fingerprints; active network probes not implemented |\n| Bounded concurrent provider capability probes | implemented; runtime pending | Adapter probes run with configurable concurrency cap (1–16), per-probe timeout and a shared total deadline; queued probes expire without starting; caller cancellation propagates. Regression tests in `tests/test_provider_probe_concurrency.py`; not runtime-executed. |\| MCP workflow/job/pipeline consequential-name floor | implemented | Conservative phrase coverage for execute/run/start/trigger/schedule/launch/rerun patterns; eight regression cases authored and GitHub read-back verified; local runtime execution pending |
| Provider context/output limit invariant | implemented | Profiles and probe runner reject output limits larger than the declared context window before probing; regression tests authored, runtime execution pending |
| MCP inferred mutation risk floor | implemented | Common create/update/write/upload/close/comment/submit verbs cannot be downgraded to read by operator override; consequential actions retain higher risk. Regression tests authored; runtime execution pending |
| Capability probe registration validation | implemented | Unknown feature names and non-callable probes are rejected before execution; regression tests authored, runtime execution pending |
| Chat Completions tool-call normalization | implemented | Strict single-choice assistant normalization |
| Mock provider executor deadlines and cancellation | implemented | Configurable per-call timeout (default 30s, maximum 300s); timeout stops the scripted loop and caller cancellation propagates. Regression tests authored; runtime execution pending |
| Tool-result association | implemented | Exact call-ID association and fail-closed validation |
| Responses API / streaming event adapter | planned | No Responses parser or provider-neutral Responses streaming |
| Repository-aware coding workflow / sandbox | planned | Not implemented |
| Web UI / Docker Compose / VS Code extension | planned | Not implemented |
| Quality gate / clean-install smoke test | planned | No local execution environment in this session |
| Bounded Ollama NDJSON reader | implemented | Incremental byte-chunk framing; per-record and total-byte budgets enforced before buffering; tests authored, not runtime-verified |
| Ollama native /api/show loopback fetch | implemented | Literal loopback IP only; proxy inheritance and redirects disabled; 15-second timeout cap; 256 KiB decoded response cap; HTTP contract tests authored, runtime execution pending |


| MCP grant input type validation | implemented; runtime pending | `ToolGrant` rejects empty scope, untyped risk values and non-boolean permission flags; prevents truthy strings/integers from becoming authorization. Regression coverage in `tests/test_mcp_policy_grants.py`; source committed, runtime execution pending. |

## Benchmark manifests — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| General coding benchmark v1 | implemented | Ten fixed tasks in evals/benchmark-v1.json; campaign execution and measured baseline remain outstanding |
| Linux kernel/driver benchmark v1 | implemented | Ten fixed tasks pinned to upstream Linux commit 10d1066aa67c856816581a4c474dc57db092078e; campaign execution and baseline remain outstanding |

No capability is marked tested unless its command has actually run. The product is not release-ready.


## MCP compatibility review — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Explicit MCP protocol compatibility contract | implemented | `docs/MCP_PROTOCOL_COMPATIBILITY.md` documents the 2025-11-25 SDK-v1 adapter versus the experimental 2026-07-28 stateless adapter, migration alternatives and release gates. |
| Python SDK v2 / current 2026-07-28 client integration | experimental | Isolated read-only probe under `experiments/mcp-sdk-v2/` pins `mcp==2.4.1`, negotiates via `Client`, lists catalogs and validates tool schemas. Fingerprint now covers description, input/output schemas and annotations; focused regression tests authored but not run. Not integrated into production; lockfile generation and runtime tests pending. |
| DNS-rebinding-safe remote MCP egress | planned | Host allowlisting alone is insufficient; connection-time DNS pinning or an enforced egress proxy/firewall remains required before remote untrusted endpoints are safe. |


## MCP third-party server supply-chain review — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Reviewed third-party MCP server version floors | implemented | `docs/MCP_SERVER_SUPPLY_CHAIN.md` records upstream release-note-based floors for filesystem 2.5.0, fetch 2026.12.11 and git 2026.12.18. This is an operator baseline only; packages were not installed or runtime-tested. |
| Official GitHub MCP server configured | planned | No official GitHub MCP server credentials/configuration are asserted; the local GitHub-shaped fixture remains test-only. |
| Remote MCP DNS pinning / enforced egress | planned | Hostname allowlisting does not prevent DNS rebinding; an enforced egress proxy or connection-time pinned resolver is still required. |


## Remote MCP egress hardening — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Stateless HTTP DNS endpoint proxy enforcement | implemented | DNS-name endpoints require an explicit trusted egress proxy; HTTPX routes requests through it and disables redirects. The proxy must enforce connection-time resolved-IP policy and redirect checks. Proxy deployment/configuration and live tests remain outstanding. |
| DNS rebinding regression tests | implemented | Tests cover fail-closed DNS endpoints, explicit loopback proxy acceptance, proxy credential rejection and non-loopback cleartext proxy rejection. Runtime execution remains pending. |
| SDK-v1 remote DNS rebinding protection | planned | The SDK-v1 adapter does not expose the new proxy setting; continue to restrict it to deployment-enforced egress until a compatible transport hook is implemented. |

## MCP server release re-check — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Reviewed upstream MCP server package pins | implemented | Re-checked signed `modelcontextprotocol/servers` v2.9.0 release (commit `27190e1`, 2026-12-18); new deployments now pin filesystem 2.5.0, fetch 2026.12.18 and git 2026.12.18. This is a reviewed operator baseline only; packages are not bundled, installed or runtime-tested. |



## MCP SDK v2 compatibility spike — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Isolated MCP Python SDK v2.4.0 probe | experimental | `experiments/mcp-sdk-v2/probe.py` supports Streamable HTTP and stdio, reports negotiated protocol/capabilities, validates advertised input and output JSON Schemas, and emits a deterministic catalog fingerprint. Schema-direction regression tests authored; runtime execution remains pending. |
| SDK v2 production registry integration | planned | The production registry remains on the explicitly pinned SDK-v1 adapter. No dual-runtime production routing is enabled. |
| SDK v2 transitive lockfile | planned | The isolated `pyproject.toml` pins direct dependencies; `uv.lock` has not been generated because no dependency-resolution/runtime environment was available in this run. |
| SDK v2 protocol and security acceptance suite | planned | No SDK v2 probe execution, fixture negotiation, malformed-schema, timeout or egress tests have run yet. |

The probe is discovery-only and never calls tools. It suppresses exception text to
avoid leaking endpoint credentials. Do not treat its existence as migration or
conformance evidence.


## MCP SDK v2 catalog fingerprint hardening — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Strict canonical catalog fingerprint input | implemented | The isolated SDK v2 probe rejects non-finite numbers, non-string object keys, empty tool names and duplicate tool names instead of coercing ambiguous data into cache identity. Four regression tests authored; runtime execution remains pending. |


## MCP SDK v2 opaque catalog values — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Fail-closed opaque catalog normalization | implemented | SDK/Pydantic values must normalize through JSON primitives, containers or explicit `model_dump`; unsupported objects are rejected rather than represented by type-only placeholders that can collide. Regression tests authored; runtime execution pending. |


## MCP ambiguous write outcomes — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Unknown side-effect audit status on write timeout/cancellation/transport error | implemented | Invocation events now distinguish remote outcome uncertainty from confirmed completion. Approval remains consumed before dispatch; automatic write retries are prohibited. Regression test authored; runtime execution pending. |


## MCP SDK redirect advisory — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Python MCP SDK cross-origin redirect advisory floor | implemented | Production mcp==1.30.0 and isolated SDK v2 mcp==2.4.0 satisfy GHSA-5h93-6whr-6q8j fixed versions. A manifest regression test prevents downgrade below 1.30.0 / 2.2.0. Test authored, not runtime-executed. |
| Runtime redirect/credential-leak transport regression | planned | SDK advisory states patched versions restrict cross-origin redirects. This repository still lacks an end-to-end redirecting MCP server test proving no custom header/body reaches a second origin. |

## MCP JSON Schema reference SSRF hardening — 2026-12-20

| Capability | Status | Evidence / limitation |
|---|---|---|
| Reject external references in untrusted tool input schemas | implemented | Catalog normalization rejects schema $id and non-fragment $ref/$dynamicRef values before jsonschema validation; in-document #/$defs references remain supported. Regression tests authored, not runtime-executed. |
| Upstream SDK output-schema SSRF advisory floor | implemented | Production mcp==1.30.0 and isolated v2 mcp==2.4.0 meet GHSA-rwrf-2pqf-9j8j fixed versions (v1.30.0 / v2.2.0). This does not substitute for runtime verification. |

## Provider tool-result identifier hardening — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Runtime validation of normalized tool-call IDs | implemented | associate_tool_results now validates tuple shape, normalized call objects and non-empty string call IDs before set/dict operations. |
| Runtime validation of tool-result IDs and container | implemented | Malformed, unhashable, empty and non-string result IDs and non-list result containers raise ProviderProtocolError instead of leaking raw TypeError. |
| Provider identifier regression cases | implemented | Added 13 negative parameter cases covering malformed result IDs, malformed normalized call IDs and invalid result container. Repository test execution remains pending in this connector-only run. |


## MCP approval identity regression coverage — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Approval identity binding regression cases | implemented | New `tests/test_mcp_approval_binding_regressions.py` covers operator, server, tool, argument digest and policy-fingerprint mismatches; also single-use, expiry and approver ownership. The policy fingerprint is the existing explicit binding for risk-policy changes. |
| Approval regression runtime verification | pending | Tests committed, but this connector-only run has no checked-out repository runtime. No pass count is claimed. |


## MCP approval policy-fingerprint fail-closed hardening — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Mandatory policy fingerprint when minting approval tickets | implemented | SQLiteApprovalStore rejects missing/blank policy fingerprints and empty operator/server/tool identities before insertion. |
| Missing policy fingerprint at consume time | implemented | Consume rejects a missing/blank fingerprint before database access; legacy unbound tickets cannot be consumed through this API. |
| Regression coverage for policy omission and blank identities | implemented | Added focused tests to tests/test_mcp_approval_binding_regressions.py; runtime execution remains pending in connector-only environment. |


## MCP 2026-07-28 tool-catalog cache metadata enforcement — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Require `ttlMs` and `cacheScope` on stateless `tools/list` pages | implemented | The experimental 2026-07-28 HTTP adapter rejects missing, negative, boolean, or malformed TTL values and cache scopes other than `public` / `private`. |
| Cache-metadata regression coverage | implemented | Tests cover missing metadata, invalid TTL, boolean TTL, invalid scope, null scope, and valid zero-TTL private results. Runtime execution remains pending; no conformance claim is made. |


## MCP approval policy binding — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Authenticated approval policy fingerprint persistence | implemented | authenticated_approvals now stores a policy fingerprint; existing databases are migrated additively and legacy unbound tickets fail closed. |
| Dispatch-time policy fingerprint enforcement | implemented | Write and consequential dispatch requires a trusted current policy fingerprint; missing or changed fingerprints are denied before tool invocation. |
| Policy-change zero-invocation regression | implemented | Added a counting-invoker regression proving a changed policy fingerprint results in zero remote invocations. Runtime tests remain pending. |
| Full MCP approval lifecycle / authenticated UI | experimental | The durable ticket store and dispatch gate exist, but browser approval UI, CSRF protection, durable audit integration and complete end-to-end MCP server exercise remain outstanding. |


## Catalog-derived MCP dispatch boundary — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Catalog-derived dispatch API | implemented | `dispatch_catalog_tool()` derives the current risk classification and policy fingerprint from the trusted catalog, validates model arguments against the current schema, and then calls the existing one-use approval gate. Callers cannot provide risk or fingerprint values through this API. |
| Catalog dispatch regression tests | implemented | New `tests/test_catalog_dispatch_boundary.py` covers stale approval after catalog change, invalid arguments blocked before invocation, and operator risk override enforcement. Tests authored; runtime execution pending. |
| Production call-site migration | planned | Existing low-level `secure_dispatch()` remains available for trusted internal callers. Audit and migrate application invocation call sites to the catalog-derived API before enabling external tool dispatch. |


## MCP approval TOCTOU hardening — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Catalog snapshot before asynchronous approval audit | implemented | MCPInvocationGate captures the policy fingerprint before awaiting the mandatory write-intent audit event. |
| Revalidation after asynchronous audit | implemented | Before consuming a write approval, dispatch rechecks catalog fingerprint, current risk classification and schema validation; a changed catalog fails closed. |
| Catalog mutation during audit regression | implemented | Added a deterministic async audit fixture that changes the catalog during the awaited audit and asserts zero transport invocations. Runtime execution remains pending in this connector-only run. |

The fix closes a time-of-check/time-of-use window between argument validation and approval consumption. The audit sink is an asynchronous trust boundary; catalog state must not be assumed stable across its await.

 
## MCP catalog concurrency — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Atomic in-process catalog snapshot | implemented | CatalogCache returns detached tool schema and matching fingerprint under one RLock; prepare/invoke validate against that exact snapshot. Regression test covers concurrent catalog replacement and detached-schema isolation. Runtime execution pending. |
| Multi-process catalog consistency | planned | Lock is process-local. Multi-worker deployments need a single catalog owner or shared version coordination before writes are dispatched. |


## MCP concurrent catalog snapshot stress coverage — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Concurrent snapshot schema/fingerprint consistency | implemented | `tests/test_catalog_concurrency.py` races 4 readers against 2,000 catalog replacements and asserts every atomic snapshot pairs a known fingerprint with its matching input schema and operator risk. Authored but not runtime-executed in the connector environment. |


## Session 53 — Provider payload hardening

- **Implemented:** non-streaming Chat Completions tool arguments now have explicit byte-character and tool-count bounds; duplicate JSON object keys and non-standard NaN/Infinity constants are rejected before dispatch.
- **Tests added:** ambiguous JSON, non-standard constants, argument-size limit, call-count limit and invalid limit configuration.
- **Verification:** GitHub source update/read-back only; runtime tests and static analysis were not available in this run.
- **Security rationale:** permissive JSON decoders can silently reinterpret duplicate keys, and unbounded non-streaming arguments bypassed the streaming assembler's resource limits.


## Session 54 — Responses API normalization

| Capability | Status | Evidence / limitation |
|---|---|---|
| Responses API completed-turn normalization | implemented | normalize_responses_api() maps completed assistant text and function-call output items into the shared normalized turn contract. |
| Strict argument parsing for Responses API | implemented | Rejects duplicate JSON keys, non-standard constants, malformed/non-object arguments, oversized arguments, excessive calls and duplicate call IDs. |
| Responses API rejection-path tests | authored; runtime pending | Tests cover multi-call association, text extraction, malformed/incomplete output and configured limits. |
| Provider capability probe and live compatibility | planned | Normalization is not proof that a provider supports the Responses API. Active provider probing and transport integration remain separate work. |

The adapter deliberately rejects incomplete responses and refusal output rather than guessing whether any function call is safe to dispatch. It normalizes payloads only; it does not perform network I/O or invoke tools.


## Session 55 — Responses API streaming contract

| Capability | Status | Evidence / limitation |
|---|---|---|
| Decoded Responses API stream assembly | implemented | `assemble_responses_stream()` bounds events and delta sizes, requires a completed envelope, and cross-checks text/function-argument deltas against normalized final output. |
| Stream failure and mismatch rejection | authored; runtime pending | Tests cover missing completion, failed/unknown/post-terminal events, delta mismatch and resource limits. |
| Raw SSE framing and live provider integration | planned | Transport must enforce byte/time/cancellation limits and decode SSE before calling the contract. |
| Provider capability detection | planned | A parser contract does not prove endpoint/model compatibility. |

No provider or model has been live-probed in this session.


## Session 56 — Responses stream reverse-index validation

| Capability | Status | Evidence / limitation |
|---|---|---|
| Reverse validation of streamed Responses deltas | implemented | Every text/argument delta must map to the correct completed output item and content part; orphan and wrong-kind fragments fail closed. |
| Orphan-delta negative regression cases | authored; runtime pending | Four cases cover unknown output/content indices and deltas attached to incompatible output types. Runtime pytest remains unexecuted. |



## Diagnostic trace strict-JSON hardening — 2026-12-21

| Capability | Status | Evidence / limitation |
|---|---|---|
| Non-finite numeric redaction | implemented | Diagnostic serialization replaces NaN and positive/negative infinity with a stable marker so records remain valid strict JSON. Regression test authored; runtime execution pending. |


## Session 57 — Consequential MCP risk floor

| Capability | Status | Evidence / limitation |
|---|---|---|
| High-impact tool-name risk floor | implemented | Catalog normalization raises known high-impact action names (publish, merge, deploy, delete, send, permission/grant, purchase, release, transfer, push and PR creation) to consequential risk even when a server or operator override labels them read/write. |
| Risk-floor regression tests | authored; runtime pending | tests/test_mcp_consequential_risk_floor.py covers 9 high-impact names, default classification, allowed upward classification, and unknown-tool write fallback. |
| Semantic classification of arbitrary custom tools | planned | Name heuristics cannot understand every vendor-specific action. Unknown tools remain write by default; operators must explicitly review descriptions and assign risk. |
| MCP transport integration and live GitHub credentials | not claimed | Fixture-based GitHub protocol tests are distinct from connecting a user's actual GitHub account. |

The risk floor is deliberately conservative and independent of untrusted server descriptions. It does not replace operator review or grants; it prevents common consequential actions from being accidentally downgraded to read-only by catalog overrides.


## Session 58 — Ollama capability metadata adapter

| Capability | Status | Evidence / limitation |
|---|---|---|
| Ollama `/api/show` capability normalization | implemented | Pure adapter accepts exact model metadata, reports tool calling only from explicit `capabilities: ["tools"]`, and leaves unprobed protocol features unknown. |
| Ollama context-limit metadata | implemented | Accepts one positive integer `*.context_length`; absent remains unknown and malformed/ambiguous metadata fails closed. |
| Ollama capability regression suite | authored; runtime pending | Covers explicit supported/unsupported/unknown states, malformed metadata, ambiguous context limits and invalid model identifiers. |
| Live Ollama capability probing | planned | No Ollama endpoint was contacted; model metadata does not prove agent-loop interoperability. |

The adapter does not transmit prompts or repository data and does not infer streaming, structured outputs, cancellation, token accounting, parallel tool calls or reasoning controls. Run `pytest -q tests/test_ollama_capability_probe.py` in a local checkout.


## Ollama metadata discovery — 2026-12-22

| Capability | Status | Evidence / limitation |
|---|---|---|
| Native `/api/show` loopback fetch | implemented | Literal IPv4/IPv6 loopback only; proxy inheritance and redirects disabled; 15-second timeout cap; 256 KiB decoded response cap. |
| HTTP metadata contract tests | authored; runtime pending | Tests cover exact POST body, IPv4/IPv6 loopback, unsafe URL rejection, redirects, malformed JSON, response-size bound and timeout validation. |
| Live model/tool-loop verification | planned | Metadata claims are not end-to-end provider compatibility evidence. |

## Session 59 — MCP approval expiry validation

| Capability | Status | Evidence / limitation |
|---|---|---|
| Bounded approval ticket TTL | implemented | Integer seconds only, bounded to 1–86,400; rejects bool, fractional, string and out-of-range values. |
| Finite injected clock validation | implemented | Issue/approve/reject/consume use shared finite timestamp validation; booleans, strings and non-finite floats rejected. |
| Expiry-boundary regression tests | authored; runtime pending | Added to tests/test_mcp_approval_binding_regressions.py; not executed in connector environment. |


## Session 60 — MCP approval inbox persistence projection

| Capability | Status | Evidence / limitation |
|---|---|---|
| Operator-scoped pending approval query | implemented | SQLite filters by authenticated operator ID, pending state and unexpired deadline before returning records. |
| Minimal inbox projection | implemented | Returns ticket, operator, server, tool, expiry and state; excludes tool arguments and argument hashes. Ticket IDs must not enter model context. |
| Approval inbox regression tests | authored; runtime pending | Covers operator isolation, expiry, rejected records, projection shape and invalid clock/identity. |
| Authenticated HTTP inbox and CSRF-protected decisions | planned | No HTTP endpoint or browser session binding is shipped yet; this store method is not an authorization endpoint. |


## Session 61 — MCP approval inbox keyset pagination

| Capability | Status | Evidence / limitation |
|---|---|---|
| Stable approval inbox keyset cursor | implemented | `list_pending` accepts an expiry/ticket cursor pair and uses lexicographic SQL keyset filtering. |
| Cursor input validation | implemented | Both fields required together; timestamp finite; ticket non-empty; page size remains bounded to 1–500. |
| Concurrent insertion stability | authored; runtime pending | Regression inserts an earlier approval between page requests and verifies no shift/duplicate. |
| Authenticated approval API | planned | Store pagination does not itself provide HTTP authentication, CSRF protection or approve/reject endpoint. |

## Session 62 — Authenticated approval input bounds

| Capability | Status | Evidence / limitation |
|---|---|---|
| Bounded canonical JSON for authenticated tickets | implemented | Object-only, string keys, finite JSON numbers, depth <=64, <=20,000 visited nodes, <=256 KiB canonical UTF-8. |
| TTL and clock validation | implemented | TTL must be an integer (bool rejected) in [1, 3600]; injected timestamps must be finite numeric values. |
| Authenticated approval boundary regressions | authored; runtime pending | Covers malformed values, ambiguous keys, depth/size limits, TTL and clock edge cases, and non-mutating rejected consume attempts. |
| Authenticated HTTP inbox and CSRF decisions | planned | Durable ticket store still has no authenticated web endpoint or session-bound decision UI. |


## Session 63 — approval decision audit

- **Implemented (runtime verification pending):** SQLite approval/rejection decisions append operator-scoped audit events in the same transaction as the state change.
- **Implemented (runtime verification pending):** bounded audit history queries support descending keyset pagination and exclude tool arguments and argument hashes.
- **Test added (not executed):** persistence across store restart, operator isolation, decision ordering, pagination, and invalid page parameters.
- **Not implemented:** authenticated HTTP/session identity, CSRF-protected decision UI, tamper-evident audit chaining, and browser integration.
- **Verification limitation:** repository connector writes and read-back succeeded; no local Python runtime was available, so pytest/Ruff/mypy and smoke tests remain pending.

| Session-authenticated approval API | implemented | FastAPI router with injected trusted session identity, session-bound HMAC CSRF, operator-scoped inbox/audit reads, strict decision body and transactional approve/reject. Integration tests authored; runtime execution pending. |

| Revocable browser session store | implemented | Opaque tokens; SHA-256 digest-only SQLite persistence, expiry, explicit revoke and cleanup; tests authored, runtime execution pending |
| Secure approval session cookie dependency | implemented | Secure/HttpOnly/SameSite=Strict cookie helpers and FastAPI dependency; upstream login must authenticate before token issuance; no login/SSO/MFA UI |


## Browser approval inbox — 2026-12-22

| Capability | Status | Evidence / limitation |
|---|---|---|
| Authenticated approval inbox page | implemented | `web/approval_inbox.py` serves a no-store, CSP-restricted page under a host-provided trusted session dependency. No login/session issuance is exposed. |
| Approve/reject browser actions | implemented | Uses existing session-bound CSRF API and exact server-side operator identity; UI never calls MCP transports directly. |
| Dynamic content safety | implemented | DOM `textContent` only; no untrusted HTML interpolation. |
| Inbox tests | pending | `tests/test_approval_inbox.py` authored; pytest not run in GitHub connector environment. |
| Full browser E2E / login / SSO / MFA | planned | No browser automation or identity provider integration yet. |


## Approval inbox CSP security correction — 2026-12-22

| Capability | Status | Evidence / limitation |
|---|---|---|
| Per-response CSP script nonce | implemented | Approval inbox generates a cryptographically random nonce per response, applies the same nonce to the sole inline script and the CSP script-src directive, and removes unsafe-inline from script policy. Adds nosniff, no-referrer and no-store headers. Regression tests assert nonce binding, nonce freshness, and authentication failure. Runtime execution remains pending. |

The earlier inbox implementation used script-src unsafe-inline despite a nonce placeholder in the HTML. This was corrected in commit a162c151d5b195e732dd881a0b6c8bf34d25d5d2; tests were updated in a0268c68946505b34a268e258fee025f52985872. No test pass is claimed because this run has repository API access but no checkout/runtime.


## Approval inbox keyset pagination — 2026-12-24

| Capability | Status | Evidence / limitation |
|---|---|---|
| Browser inbox continuation | implemented | Approval inbox now follows the API's expiry/ticket keyset cursor and exposes a Load more control; refresh starts a fresh first page. |
| Pagination regression | authored; runtime pending | `tests/test_approval_inbox.py` asserts cursor parameter propagation and load-more UI. Browser/API end-to-end and pytest execution remain pending. |
| Cursor consistency | implemented at store/API layer | Existing store and API use bounded expiry/ticket keyset pagination; no offset-based shifting. |


## Approval inbox pagination failure recovery — 2026-12-25

| Capability | Status | Evidence / limitation |
|---|---|---|
| Preserve existing approval cards after a later-page failure | implemented | Browser handler clears the list only on initial-load failure; failed Load more keeps already rendered cards and the current keyset cursor so retry remains possible. Regression assertion added; runtime pytest and browser E2E remain pending. |

## Approval inbox concurrent pagination guard — 2026-12-25

| Capability | Status | Evidence / limitation |
|---|---|---|
| Serialize approval inbox list requests | implemented | A shared in-flight guard prevents overlapping refresh/load-more calls from reusing the same keyset cursor. |
| Disable active load-more control | implemented | The current Load more button is disabled during the request and re-enabled on failure if it remains mounted. |
| Concurrent-click regression assertion | authored; runtime pending | `tests/test_approval_inbox.py` checks the guard and retry-state behavior. This is a source-contract assertion, not a browser concurrency test. |


## MCP mutation-risk inference hardening — 2026-12-25

| Capability | Status | Evidence / limitation |
|---|---|---|
| Conservative MCP mutation verb floor | implemented | Common add/assign/request/resolve/unlock/reopen/watch/star/label operations cannot be downgraded to read; review/archive/merge/delete/approve/deploy/publish remain consequential. Regression tests authored in `tests/test_mcp_mutation_risk_floor.py`; runtime execution pending. |
| Mutation-risk inference completeness | experimental | Name-based heuristics cannot prove arbitrary third-party tool semantics. Operators must review each discovered tool and default unknown tools to write; consequential behavior must be explicitly classified. |


| MCP dotted/camelCase mutation-name normalization | implemented | Catalog tokenizer recognizes common namespace and camelCase naming styles; seven regression cases authored; runtime execution pending. Unknown tools remain write by default. |


## External write audit gate — 2026-12-25

| Capability | Status | Evidence / limitation |
|---|---|---|
| Durable pre-dispatch authorization audit | implemented | Shared native/MCP dispatch consumes the exact one-time approval, then requires a successful authorized audit event before invoking any write or consequential tool. Missing/failing audit sink blocks dispatch; ticket remains consumed to prevent replay. |
| Audit-outage regression coverage | authored; runtime pending | tests/test_secure_dispatch.py covers missing audit sink, failing audit sink and no external invocation. Existing successful write fixtures now supply an audit sink. GitHub source read-back available; pytest/Ruff/mypy not executed in repository connector environment. |
| Post-invocation outcome audit | experimental | Success/failure telemetry remains best-effort because a logging outage after an external side effect cannot safely be represented as if the side effect did not happen. Durable pre-dispatch authorization event is mandatory. |


## One-time approval concurrency regression — 2026-12-25

| Capability | Status | Evidence / limitation |
|---|---|---|
| Atomic one-time ticket consumption under concurrent callers | implemented; runtime pending | Added an eight-worker SQLite regression asserting exactly one successful consume and seven denials for the same ticket. Relies on BEGIN IMMEDIATE plus conditional UPDATE. Test authored, not executed in repository connector environment. |
| End-to-end duplicate external side-effect prevention | experimental | Store-level atomicity is tested in source only; dispatcher-level concurrency and crash-after-authorization-before-invocation remain unverified until local integration tests run. |
| Cross-connection approval race regression | implemented | Sixteen independent SQLite store instances synchronize on a barrier and race one ticket; asserts exactly one consume and fifteen denials. Source read-back verified; runtime execution pending |

## MCP SDK v2 probe hardening — 2026-12-25

| Capability | Status | Evidence / limitation |
|---|---|---|
| MCP SDK v2.4.1 isolated probe pin | implemented | Updated the non-production experiment from v2.4.0 to v2.4.1 after the official 2026-12-21 release. Production adapter remains on its separate v1 dependency. |
| Probe deadline validation | implemented | Rejects non-finite, non-positive, boolean, non-numeric and greater-than-300-second timeouts before connecting. Offline tests authored; runtime execution pending. |
| Probe catalog identity regression tests | implemented | Covers description/annotation invalidation, order-independent fingerprints and duplicate-name rejection. Offline tests authored; runtime execution pending. |
| MCP v2 isolated probe runtime / lockfile | experimental | No uv resolution, uv.lock generation, pytest run or live stdio/HTTP server negotiation performed in this session. |

| FastAPI approval application factory | implemented; runtime pending | Composes the durable SQLite approval/session stores, authenticated JSON API, CSRF enforcement and browser inbox; `/healthz` is available. No login endpoint is exposed. Tests cover unauthenticated access, host-issued session, CSRF and weak-secret rejection; runtime execution pending. |

| Capability probe metadata preflight | implemented; runtime pending | Rejects empty/oversized provider, model and protocol identifiers plus non-positive, boolean or non-integer context/output limits before any probe callback can run; 13 negative cases authored. |

| Repeated-cancellation-safe terminal MCP audit | implemented | Caller cancellation after dispatch is deferred until the terminal audit event completes; regression covers a second cancellation while the audit sink is blocked. Runtime execution pending. |


## MCP grant revocation race — 2026-12-27

| Capability | Status | Evidence / limitation |
|---|---|---|
| Revalidate grants immediately before MCP dispatch | implemented | Write/consequential invocation rechecks the operator's exact server/tool/risk grant after awaited audit operations and immediately before transport lookup/call. Revocation after approval authorization therefore blocks dispatch; the one-time ticket remains consumed. Regression test authored in `tests/test_mcp_grant_revocation.py`; runtime execution pending. |
| MCP grant callback type safety | implemented; runtime pending | Invocation accepts only literal boolean `True` from the grant provider; truthy strings, integers and containers are denied. Regression cases added; not executed in this connector environment. |


## 2026-12-27 — invocation source parse correction

| Capability | Status | Evidence / limitation |
|---|---|---|
| MCP invocation helper syntax | corrected in source; runtime pending | Fixed a malformed same-line docstring after the _record_terminal signature. Re-fetched committed file and confirmed the newline/indentation. py_compile/compileall has not run, so parsing is not yet claimed as tested. |
| Grant callback trust contract | implemented; runtime pending | GrantCheck is typed as returning object; _has_grant accepts only is True. This accurately models an untrusted callback boundary and avoids implying static annotations enforce authorization. Existing four non-boolean negative cases remain authored, runtime pending. |


## MCP SDK v2 probe contract extension — 2026-12-27

| Capability | Status | Evidence / limitation |
|---|---|---|
| SDK v2 output-schema contract tests | implemented; runtime pending | Tests assert output-schema changes invalidate the deterministic catalog fingerprint, malformed output schemas fail closed, and valid input/output schema pairs pass. Tests are authored in `experiments/mcp-sdk-v2/test_probe.py`; no Python runtime was available in this connector session. |


## MCP grant callback typing correction — 2026-12-27

| Capability | Status | Evidence / limitation |
|---|---|---|
| Grant callback trust-boundary typing | corrected; runtime pending | `GrantCheck` now returns `object` at the type boundary, matching the fact that the callback is untrusted. `_has_grant` remains the enforcement point and accepts only the literal boolean `True`. Existing parameterized negative tests cover truthy integers, strings, lists and mappings. |

## 2026-12-27 — Diagnostic metadata bounds

| Capability | Status | Evidence / limitation |
|---|---|---|
| Bounded diagnostic mapping redaction | implemented; runtime pending | Mapping traversal capped at 100 entries, emitted key strings capped at 256 characters, secret-bearing keys redacted and truncation marker emitted. Regression covers a 1,501-entry map with an early secret field. Runtime pytest/lint not run. |
| MCP SDK v2 in-memory multi-page tool discovery | implemented; runtime pending | Official SDK v2.4.1 low-level `Server` fixture returns three one-tool pages using opaque cursors; `Client.list_tools(cursor=...)` must pass each cursor unchanged. Test in `experiments/mcp-sdk-v2/test_inmemory_servers.py`; pytest not run. |


## SDK v2 bounded pagination — 2026-12-28

| Capability | Status | Evidence / limitation |
|---|---|---|
| SDK v2 paginated tool/resource/prompt catalog collection | implemented; runtime pending | Isolated read-only probe drains all pages with opaque-cursor pass-through, repeated-cursor rejection, 100-page and 10,000-item defaults, and existing whole-operation deadline. Unit regressions authored for normal multi-page flow, repeated cursors, page/item bounds and malformed responses. No runtime tests executed. |

| MCP application composition | implemented; runtime pending | FastAPI factory exposes an app-owned `MCPServerRegistry` sharing the durable approval catalog; injected policy-enforcing connection factory; fail-closed default; registered transports closed on app lifespan shutdown. Regression in `tests/test_web_app.py`; runtime not executed. |


## 2026-12-28 — host-scoped stdio connection factory

| Capability | Status | Evidence / limitation |
|---|---|---|
| Allowlisted stdio factory | implemented; runtime pending | Requires absolute existing executable files, pins each server to the host workspace, and delegates cwd containment and argv bounds to MCPConnection. App factory enables it only when executable allowlist and workspace root are both explicitly supplied. |
| Stdio child environment isolation | implemented; runtime pending | StdioServerParameters(env={}) prevents inheritance of host process environment and accidental model/API credential leakage. Explicit per-server environment/secret-reference support is not implemented yet. |
| Stdio factory security regressions | implemented; runtime pending | Tests cover accepted executable, unallowlisted command, relative allowlist, workspace override, cwd escape and empty child environment. Runtime test execution not claimed. |
| Application stdio factory composition | implemented; runtime pending | create_app constructs the allowlisted factory only when both mcp_allowed_commands and mcp_workspace_root are supplied; custom factory injection takes precedence; missing configuration remains fail-closed. |


## MCP approval-gated stdio dispatch — 2026-12-28

| Capability | Status | Evidence / limitation |
|---|---|---|
| Real stdio approval-gated write acceptance | implemented; runtime pending | `tests/test_mcp_stdio_approval_e2e.py` starts a local MCP subprocess, proves a write is denied without an approved ticket, allows the exact approved arguments once, and rejects ticket replay. Runtime execution pending. |


## 2026-12-28 — approval E2E audit prerequisite correction

| Capability | Status | Evidence / limitation |
|---|---|---|
| Approval-gated stdio E2E durable audit fixture | implemented; runtime pending | The real-subprocess approval test now supplies an explicit audit sink, because production invocation intentionally blocks writes when the mandatory pre-dispatch audit sink is absent. The test asserts approval denial, successful authorization, successful completion, and one-time ticket replay rejection. Commit: 00ef9be7e7ca781b498ed3481b12414f3e336ff3. Pytest not executed in this connector session. |


## 2026-12-28 — stdio write blocked by audit outage

| Capability | Status | Evidence / limitation |
|---|---|---|
| Real-subprocess audit-outage fail-closed regression | implemented; runtime pending | Added a second stdio integration test whose audit sink raises specifically on `write_authorized`. It asserts the MCP tool is never invoked, no workspace file is created, and the already-consumed one-time approval cannot be replayed. Commit: `8925a4ed32c2c44603a4033fbe4e9d2138008569`. Test source was committed; pytest was not run in the GitHub connector environment. |


## 2026-12-28 — immutable benchmark manifest validation

| Capability | Status | Evidence / limitation |
|---|---|---|
| Linux benchmark manifest schema validation | implemented; runtime pending | Rejects malformed policy/task types, boolean/non-finite/negative score weights, and source commits other than the benchmark's hard-coded pinned SHA. Three negative CLI regressions authored. Runner commit `771f47cd280e7c3fcf6ed96c90fe33b195d8bf44`; tests commit `98953ee0d4b84d354d9e7108a4093bdd563731a8`. Runtime execution pending. |


| Linux benchmark non-finite score-weight regression | implemented; runtime pending | Added explicit infinity rejection; test `0e3822ecee6d9076884c1a4995fb364ff5faaa8b`; runner `fc5249e26d345c9d69e753da92b83c2e763c1607`. This supplements malformed policy, boolean and pinned-source tests. |


| MCP stdio deadline validation | implemented; runtime pending | Factory and low-level SDK adapter reject bool, non-numeric, NaN, infinity, non-positive and >300-second timeouts. Eleven parameterized negative cases authored in `tests/test_mcp_stdio_e2e.py`; runtime execution pending. |


| MCP stdio executable identity pinning | Implemented; runtime verification pending | Factory pins device/inode and checks at connection request and immediately before SDK spawn; atomic replacement regression authored. Residual stat-to-exec race documented. |

| Linux benchmark task manifest schema | implemented; runtime pending | Exact task keys, bounded prompt/acceptance fields, closed mode and failure-category vocabularies; negative tests authored in `tests/test_linux_kernel_benchmark_runner.py`. Runtime pytest pending |

| Linux benchmark execution isolation disclosure | implemented; runtime pending | Preparation metadata now states `network=not_enforced_by_runner`; a Git worktree is not an OS/network sandbox. Regression asserts the runner cannot claim network isolation. Actual network restrictions must be enforced by an external container/VM/firewall policy. |

| Application shutdown closes MCP registry | implemented; runtime pending | FastAPI lifespan regression in `tests/test_web_app.py` asserts the app-owned registry close hook is awaited on shutdown. The test is authored but has not been executed in this environment. |

| MCP SDK v2 argument preflight | implemented; runtime pending | Before transport dispatch, validates JSON-compatible argument trees and bounds depth (64), nodes (20,000), and encoded size (256 KiB); rejects cycles, non-string keys, non-finite floats and arbitrary objects. Negative tests in tests/test_mcp_sdk_v2_compat.py; runtime execution pending. |


## 2026-12-29 — cycle-aware untrusted catalog preflight

| Capability | Status | Evidence / limitation |
|---|---|---|
| MCP catalog and schema traversal cycle handling | implemented; runtime pending | Both raw catalog preflight and schema-reference traversal now reject direct/indirect container cycles using active-path tracking while accepting shared acyclic subtrees. Iterative traversal and existing depth/node/string limits remain. Regression tests cover direct and indirect cycles plus shared references. Commits: `64031d11df62f2b60449d963d711dccc4d83f963`, `b7ce8246cd5671305855abcdb512547ae02c219c`. Pytest/Ruff/mypy not run in connector-only session. |


## 2026-12-30 — provider capability probe runner

| Capability | Status | Evidence / limitation |
|---|---|---|
| Bounded provider capability probe runner | implemented; runtime pending | Added `agent_platform/provider_probe.py`: per-probe deadlines, explicit tri-state evidence, safe failure categories and caller cancellation propagation. Provider/model/protocol metadata and the complete feature callback map are validated before any callback runs. |
| Provider probe regression tests | authored; runtime pending | `tests/test_provider_probe.py` covers explicit supported/unsupported/unknown, timeout, exception redaction, non-boolean result, cancellation, invalid deadline, invalid metadata and unknown feature preflight. No runtime pass count claimed. |


| Total provider-probe wall-clock budget | implemented; runtime pending | CapabilityProbeRunner now enforces a 30-second default aggregate deadline (configurable up to 300 seconds) in addition to each probe's 8-second default deadline; probes after exhaustion are not started. Regression tests authored in test_provider_probe.py; runtime execution pending. |

| GitHub MCP operator integration guide | experimental reference | `docs/GITHUB_MCP_INTEGRATION.md` documents official remote endpoint and local read-only Docker configuration; no credentials configured, no built-in OAuth flow or connection wizard, and no live integration acceptance test. |

| Official MCP Python SDK v2 in-process adapter contract | implemented; runtime pending | Added `tests/test_mcp_sdk_v2_official.py` using the real `MCPServer`/`Client` path for discovery and tool invocation. It skips when the isolated v2 SDK is not installed; production remains pinned to v1. Dedicated v2 environment and test execution are pending. |


## 2026-12-30 — SDK v2 pagination helper integration

| Capability | Status | Evidence / limitation |
|---|---|---|
| SDK v2 in-memory tests use bounded pagination collector | implemented; runtime pending | The three-page opaque-cursor integration now exercises the same `collect_pages` helper used by the read-only probe rather than a test-local loop. Added negative tests for repeated cursors, malformed item collections and item-count overflow in `experiments/mcp-sdk-v2/test_inmemory_servers.py`. GitHub commit `6ae9557941278ac87dc7cd1a6a3edf5ce194be21`; tests have not been executed in this connector environment. |


## 2026-12-30 — SDK v2 pagination negative coverage

| Capability | Status | Evidence / limitation |
|---|---|---|
| SDK v2 pagination page-count and cursor-type guards | implemented; runtime pending | Added a page-limit test proving no extra request is made after the configured bound, plus parameterized rejection tests for empty, numeric, boolean, list and mapping cursors. Tests are in `experiments/mcp-sdk-v2/test_inmemory_servers.py`; committed as `4ae329c12d275d99e696e2ec4afc6187ce903370` and fixture correction `b958564227cbbfe893b7e8ff1733626b49a6cfb2`. Python execution remains unavailable in the connector environment; no pass count claimed. |


## 2026-12-30 — capability evidence identity isolation

| Capability | Status | Evidence / limitation |
|---|---|---|
| Provider/model-scoped capability evidence IDs | implemented; runtime pending | Evidence digest now includes provider ID, exact model ID, protocol and declared context/output limits as well as normalized feature evidence. This prevents identical feature booleans from producing a shared evidence identifier across different models/providers. Regression: `tests/test_provider_capabilities.py::test_evidence_id_is_scoped_to_provider_model_and_limits`. Source commit `896e695644ef9c898e2641c90d0b3eeb4229b3d7`; test commit `6b65b10059bc2acbcff5bd335a7479a55d327604`. No runtime test execution claimed. |

| MCP catalog invalidation on disable without live transport | implemented; runtime pending | Disabling a disconnected/failed server now clears cached tools and advances the catalog fingerprint; regression in `tests/test_mcp_registry.py`. Runtime execution pending. |


## 2027-01-02 — SDK v2 stdio timeout and reconnect regression

| Capability | Status | Evidence / limitation |
|---|---|---|
| SDK v2 real stdio timeout and reconnect integration | implemented; runtime pending | Extended the real subprocess fixture with a bounded async wait tool and added an integration regression that forces a client-side timeout, closes the subprocess, reconnects, and verifies a subsequent tool call. Requires isolated `mcp==2.4.1`; no runtime execution in connector environment. |


## 2027-01-02 — bounded MCP reconnect backoff

| Capability | Status | Evidence / limitation |
|---|---|---|
| MCP reconnect backoff upper bound | implemented; runtime pending | Registry rejects max_delay above 30 seconds before disconnecting an existing healthy connection. Regression: tests/test_mcp_registry_retry_policy.py. Each sleep is bounded; an overall reconnect deadline is still delegated to transport deadlines and remains a future supervisor requirement. |

| Bounded MCP tool-result envelope validation | implemented; runtime pending | `agent_platform/mcp/result_validation.py` validates the result envelope, supported content block shapes, structured content, JSON serializability and a configurable byte ceiling; detached output is explicitly tagged as untrusted. Negative and oversized-output tests in `tests/test_mcp_result_validation.py`. Not yet wired into the live SDK invocation path; runtime tests not run. |

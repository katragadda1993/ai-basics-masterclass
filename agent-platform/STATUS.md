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

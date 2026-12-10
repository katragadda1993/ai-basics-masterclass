# Product status

Last repository update: 2026-12-10

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone `agent-platform/` boundary | Implemented | Product remains separate from curriculum |
| Local web UI and Ollama chat | Implemented | Requires Ollama installed and running |
| SQLite task history | Implemented | Existing vertical slice |
| Loopback-only model boundary | Implemented | Independent security review remains |
| MCP local grant/policy primitives | Implemented | Exact server/tool identity, fail-closed grants, per-call write gate, argument-bound approval digest |
| MCP deterministic catalog cache | Implemented | Stable fingerprint, replacement, invalidation, task-scoped selection, defensive copies, Draft 2020-12 schema and argument validation |
| MCP policy and catalog tests | Added, not executed in this run | Catalog and policy tests plus 9 host invocation tests; execution still required |
| MCP invocation boundary | Implemented, not runtime-verified | Schema validation precedes policy; exact-argument approval digest; bounded JSON/text results; no automatic retries; injected transport only |
| MCP transport/client and server lifecycle | Planned | No stdio or Streamable HTTP transport is wired yet |
| MCP JSON Schema validation | Implemented | Draft 2020-12 schema validation and invocation-argument validation; transport wiring still pending |
| MCP progress/cancel/reconnect/pagination | Planned | Not implemented |
| Durable approval UI and audit integration | Planned | Policy primitive is not yet connected to persistence/UI |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | Native app only; no sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Local evaluation/benchmark suite | Planned | Not implemented |

## Current quality-gate record

- GitHub file writes: successful; commits verified in the repository.
- Focused policy/catalog tests, full suite, lint, type checks, dependency audit, clean install and runtime smoke test: **not run in this automation environment**.
- No release or production-readiness claim.
- Hosted CI remains unchanged and disabled/not configured.

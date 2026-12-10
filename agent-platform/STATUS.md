# Product status

Last repository update: 2026-12-10

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone `agent-platform/` boundary | Implemented | Product remains separate from curriculum |
| Local web UI and Ollama chat | Implemented | Requires Ollama installed and running |
| SQLite task history | Implemented | Existing vertical slice |
| Loopback-only model boundary | Implemented | Independent security review remains |
| MCP local grant/policy primitives | Implemented | Exact server/tool identity; fail-closed grants |
| MCP deterministic catalog cache | Implemented | Fingerprint, replacement, invalidation, task-scoped selection, defensive copies and Draft 2020-12 validation |
| MCP invocation boundary | Implemented, not runtime-verified | Schema validation before policy; bounded JSON/text; injected transport only |
| MCP one-time approval consumption | Implemented, not runtime-verified | Atomic within one host process; consumed before dispatch; no durable/cross-process ledger |
| MCP policy/catalog/host tests | Added, not executed in this run | Includes argument rejection, denied grants, exact approval, replay and concurrent replay |
| MCP transport/client and server lifecycle | Planned | No stdio or Streamable HTTP transport is wired yet |
| MCP progress/cancel/reconnect/pagination | Planned | Not implemented |
| Durable approval UI and audit integration | Planned | In-process primitive not connected to persistence/UI |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | Native app only; no sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Local evaluation/benchmark suite | Planned | Not implemented |

## Current quality-gate record

- GitHub writes: successful only when returned commit SHAs are verified.
- Focused MCP tests, full suite, lint, type checks, dependency audit, clean install and runtime smoke test: **not run in this automation environment**.
- Benchmark impact: no measured task benchmark yet; new tests target replay and concurrent duplicate-dispatch failure modes.
- No release or production-readiness claim.
- Hosted CI remains unchanged and disabled/not configured.

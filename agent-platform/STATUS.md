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
| MCP approval tickets | Implemented, not runtime-verified | Opaque random tickets; exact argument binding; atomic single-use consumption; monotonic TTL (default 5 minutes); expired-ticket cleanup; still process-local, no durable ledger |
| MCP policy/catalog/host tests | Added, not executed in this run | Includes denial, malformed arguments, replay, argument substitution and concurrent duplicate-dispatch cases |
| MCP transport/client and server lifecycle | Planned | No stdio or Streamable HTTP transport is wired yet |
| MCP progress/cancel/reconnect/pagination | Planned | Not implemented |
| Durable approval UI and audit integration | Planned | In-process primitive not connected to persistence/UI |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | Native app only; no sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Local evaluation/benchmark suite | Planned | Not implemented |

## Current quality-gate record

- GitHub file writes: successful; returned commit SHAs recorded in automation results.
- Focused MCP tests, full suite, lint, type checks, dependency audit, clean install and runtime smoke test: **not run in this automation environment**.
- Benchmark impact: no benchmark run; regression tests now cover replay, argument substitution and concurrent approval reuse.
- Remaining risk: process-local tickets are lost on restart and do not coordinate across workers; remote timeout outcome remains ambiguous and requires operator inspection. TTL limits stale approval exposure but does not provide durable approval state.
- No release or production-readiness claim.
- Hosted CI remains unchanged and disabled/not configured.

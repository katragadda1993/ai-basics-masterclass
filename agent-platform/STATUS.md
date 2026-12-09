# Product status

Last repository update: 2026-12-10

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone `agent-platform/` boundary | Implemented | Product remains separate from curriculum |
| Local web UI and Ollama chat | Implemented | See README; requires Ollama installed and running |
| SQLite task history | Implemented | Existing vertical slice |
| Loopback-only model boundary | Implemented | Existing implementation; independent security review remains |
| MCP local grant/policy primitives | Implemented | Exact server/tool identity, fail-closed grants, per-call write gate, argument-bound approval digest |
| MCP policy regression tests | Added, not executed in this run | Five focused tests cover deny-by-default, mismatched identity, write gating, changed arguments and untrusted output limits |
| MCP transport/client and server lifecycle | Planned | No stdio or Streamable HTTP transport is wired yet |
| MCP schema validation/catalog cache/progress/cancel | Planned | Not implemented |
| Durable approval UI and audit integration | Planned | Policy primitive is not yet connected to persistence/UI |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | Native app only; no sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Local evaluation/benchmark suite | Planned | Not implemented |

## Current quality-gate record

- GitHub file writes: successful; commits verified in the repository.
- Automated tests, lint, type checks, dependency audit, clean install and runtime smoke test: **not run in this automation environment**.
- No release or production-readiness claim.
- Hosted CI remains unchanged and disabled/not configured.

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
| MCP approval tickets | Implemented; tests added, not executed | Opaque random tickets; exact argument binding; SQLite-backed hash-only ledger option survives restart and atomically consumes across processes; bounded TTL and queue; in-memory default remains available |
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
- Benchmark impact: no benchmark run. Added regression tests for cross-host restart survival, cross-host concurrent consumption and hash-only ticket storage; execution remains pending.
- Remaining risk: SQLite approval-store wiring and tests are not runtime-verified; deployments must explicitly inject `SQLiteApprovalStore` using the same local database path. In-memory remains the default. Remote timeout outcome remains ambiguous; consumed tickets require a fresh human approval after uncertain dispatch.
- No release or production-readiness claim.
- Hosted CI remains unchanged and disabled/not configured.
\n## Design review (this session)\n\n- Compared process-local opaque tickets (lowest operational cost, no restart safety), reusable signed argument digests (easy to scale but replay-prone), and a transactional SQLite ledger (chosen optional path; durable and single-use without a service dependency).\n- Failure invariant: consume before dispatch; never auto-retry a remote write after timeout because commit status may be unknown. Expired tickets are pruned on issuance; bearer tokens are never stored, only SHA-256 hashes.\n- No claim of multi-worker readiness until the SQLite tests and API integration are executed.\n
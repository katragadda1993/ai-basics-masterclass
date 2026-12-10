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
| MCP approval tickets | Implemented; tests committed, execution pending | `MCPHost(approval_store=...)` now wires the hash-only SQLite ledger for restart-safe, cross-process atomic consumption; in-memory default remains available |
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
- Remaining risk: SQLite approval-store wiring is now present, but the regression tests remain unexecuted; deployments must explicitly inject `SQLiteApprovalStore` using the same local database path. In-memory remains the default. Remote timeout outcome remains ambiguous; consumed tickets require a fresh human approval after uncertain dispatch.
- No release or production-readiness claim.
- Hosted CI remains unchanged and disabled/not configured.

## Design review (this session)

- Fixed a real integration gap: README documented `MCPHost(..., approval_store=...)`, but the host constructor did not accept or invoke the store. Added an `ApprovalStore` protocol and routed ticket issue/consume through the injected ledger. Persistent expiry uses wall-clock time; in-memory expiry remains monotonic.
- Added `tests/test_approval_store.py`: restart survival, exact-argument mismatch consumption, eight independent host instances racing to consume one ticket, hash-only persistence/file mode, and schema rejection before dispatch. These tests are committed but not executed in this environment.
- Quality gate: not run (no repository checkout/runtime in this automation environment). No test, lint, type-check, smoke, dependency audit or benchmark result is claimed.

- Compared process-local opaque tickets (lowest operational cost, no restart safety), reusable signed argument digests (easy to scale but replay-prone), and a transactional SQLite ledger (chosen optional path; durable and single-use without a service dependency).
- Failure invariant: consume before dispatch; never auto-retry a remote write after timeout because commit status may be unknown. Expired tickets are pruned on issuance; bearer tokens are never stored, only SHA-256 hashes.
- No claim of multi-worker readiness until the SQLite tests and API integration are executed.

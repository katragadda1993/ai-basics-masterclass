# Product status

Last repository update: 2026-12-10

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone agent-platform folder | Implemented | Separate from curriculum |
| Web UI, Ollama chat, SQLite task history | Implemented | Local model must be installed |
| MCP policy, catalog, schema validation and invocation gate | Implemented | Transport-independent primitives |
| MCP one-time approval tickets | Implemented; runtime verification pending | Optional hash-only SQLite ledger |
| MCP stdio/Streamable HTTP adapter | Implemented; partial integration test added | Official SDK 2.x, allowlists, bounded pagination/deadlines |
| Local mock MCP server | Implemented; tests added, execution pending | Real stdio subprocess; tool/resource/prompt, invocation and client deadline fixture |
| Local MCP configuration registry | Implemented; expanded tests, execution pending | Atomic JSON, cross-process flock serialization, mode 0600, env-reference-only credentials; not wired to UI/host lifecycle |
| GitHub MCP integration | Planned | No product-side server configured |
| Remote MCP acceptance suite | Planned | OAuth, reconnect, cancellation, failure injection pending |
| MCP settings UI and lifecycle manager | Planned | Registry is not yet wired into web UI or host lifecycle |
| Durable task worker and event stream | Planned | Current task API is synchronous |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | No sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Evaluation benchmark | Planned | Not implemented |

## Quality-gate record

- Repository baseline inspected: app currently exposes Ollama chat and SQLite task history; MCP registry remains disconnected from API/UI/host lifecycle.
- Change prepared: registry operations now serialize read-modify-write across processes using an advisory lock, use atomic replacement plus directory fsync, reject symlinked registry/lock paths, normalize names case-insensitively, and reject query/fragment endpoint strings.
- Tests added: concurrent upserts, case-insensitive replacement/removal, symlink rejection, endpoint query rejection, permissions.
- Runtime tests, lint, type checks, dependency audit and smoke test: not run; no local checkout/runtime is available.
- Benchmark impact: unmeasured.
- Remaining risks: advisory locks assume a local POSIX filesystem; registry-to-host lifecycle and UI remain absent; URL checks are syntactic and do not prevent SSRF, DNS rebinding or redirect abuse at connection time.
- No release or production-readiness claim. Hosted CI remains unchanged.

## Design review

Compared (1) SQLite transactions, (2) an in-process mutex, and (3) a POSIX advisory lock plus atomic file replacement. Chose (3) to retain the existing lightweight JSON format while preventing lost updates between multiple local processes. An in-process mutex would not protect separate workers; SQLite is preferable once registry metadata must be transactionally joined with audit and lifecycle state.

Failure cases addressed: interrupted writes leave the previous file intact; directory fsync improves rename durability; symlink substitution is rejected; concurrent writers serialize. The lock is advisory and requires cooperating processes on a local POSIX filesystem. It is not a defense against a malicious same-user process with write access to the directory.

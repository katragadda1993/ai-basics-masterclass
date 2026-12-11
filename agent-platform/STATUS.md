# Product status

Last repository update: 2026-12-11

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone product folder | Implemented | Separate from curriculum |
| Web UI, Ollama chat, SQLite task history | Implemented | Local model must be installed |
| MCP policy, catalog, schema validation and invocation gate | Implemented | Transport-independent primitives |
| MCP one-time approval tickets | Implemented; runtime verification pending | Optional hash-only SQLite ledger; symlink-safe final database path on POSIX |
| MCP stdio/Streamable HTTP adapter | Implemented; partial integration test added | Official SDK 2.x, allowlists, bounded pagination/deadlines |
| Local mock MCP server | Implemented; tests added, execution pending | Real stdio subprocess; tool/resource/prompt, invocation and client deadline fixture |
| Local MCP configuration registry | Implemented; expanded tests, execution pending | Atomic JSON, cross-process flock serialization, mode 0600, env-reference-only credentials; not wired to UI/host lifecycle |
| Loopback MCP configuration API | Implemented; runtime verification pending | CRUD only; direct peer loopback check and Origin/Host validation for browser-originated requests |
| GitHub MCP integration | Planned | No product-side server configured |
| Remote MCP acceptance suite | Planned | OAuth, reconnect, cancellation, failure injection pending |
| MCP settings UI and lifecycle manager | Planned | Registry is not yet wired into web UI or host lifecycle |
| Durable task worker and event stream | Planned | Current task API is synchronous |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | No sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Evaluation benchmark | Planned | Not implemented |

## Quality-gate record — 2026-12-11

- Repository inspected: MCP approval ledger uses SQLite transactions and stores ticket hashes, but opened its configured path before checking whether the final path component was a symlink.
- Change committed: approval-store initialization now opens the final database path with POSIX `O_NOFOLLOW`, verifies a regular file with `fstat`, and applies mode `0600` through the open descriptor before SQLite opens it.
- Regression tests added: reject a symlink without modifying its target, and verify newly created database permissions.
- Runtime pytest, lint, type checks, dependency audit and smoke test: not run; no local checkout/runtime is available.
- Benchmark impact: unmeasured.
- Residual risk: `O_NOFOLLOW` protects the final path component on supported POSIX systems, not malicious replacement of parent directories by another process with the same account. Keep the state directory owned by the application user with restrictive directory permissions. Windows needs a separate reparse-point-safe implementation; this change does not claim equivalent Windows protection.
- No release or production-readiness claim. Hosted CI remains unchanged.

## Design review

Three approaches were considered: (1) rely on `Path.is_symlink()` before SQLite opens the file, (2) use `O_NOFOLLOW` and validate the opened descriptor, or (3) move the ledger to a service-managed database with an OS-specific secure file policy. Chose (2) as a small local hardening step that preserves the current SQLite schema and API. A pre-check alone has a check/use race; a separate service is disproportionate at this stage.

The change protects against a configured database filename that already resolves through a final-component symlink. It does not protect against a malicious same-user process replacing parent directories, nor does it solve network-filesystem locking semantics. Tests deliberately assert the target file's contents and mode remain unchanged on rejection.

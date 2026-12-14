# Product status

Last repository update: 2026-12-14

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone product folder | Implemented | Separate from curriculum |
| Web UI, Ollama chat, SQLite task history | Implemented | Local model must be installed |
| Ollama model metadata capability probe | Implemented; tests added, execution pending | Exact installed-model check; metadata is not runtime conformance proof |
| MCP policy, catalog, schema validation and invocation gate | Implemented | Transport-independent primitives; catalog now enforces tool-count, per-tool, total metadata and description limits |
| MCP one-time approval tickets | Implemented; runtime verification pending | Optional hash-only SQLite ledger; symlink-safe final database path on POSIX |
| MCP stdio/Streamable HTTP adapter | Implemented; partial integration test added | Official SDK 2.x, allowlists, bounded pagination/deadlines |
| Local mock MCP server | Implemented; tests added, execution pending | Real stdio subprocess; tool/resource/prompt, invocation and client deadline fixture |
| Local MCP configuration registry | Implemented; expanded tests, execution pending | Atomic JSON, cross-process flock serialization, mode 0600, env-reference-only credentials; not wired to UI/host lifecycle |
| Loopback MCP configuration API | Implemented; runtime verification pending | CRUD only; direct peer loopback check and Origin/Host validation for browser-originated requests |
| GitHub MCP integration | Planned | No product-side server configured |
| Remote MCP acceptance suite | Planned | OAuth, reconnect, cancellation, failure injection pending |
| MCP manager and FastAPI lifecycle API | Implemented; runtime verification pending | Lifespan-owned manager, SQLite approval ledger, explicit loopback status/start/stop/reconcile routes; no HTTP tool invocation |
| MCP settings UI and effective grant management | Partial | Declarative profile editor exists; live status/start/stop controls and effective grant UI remain pending |
| Durable task worker and event stream | Planned | Current task API is synchronous |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | No sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Evaluation benchmark specifications and run-manifest schema | Implemented; execution pending | Versioned general 10-task and Linux kernel/driver 10-task suites plus strict run JSON Schema and unscored example under `benchmarks/`; no runner, fixtures, validators or baseline scores yet |

## Quality-gate record — 2026-12-14 (approval timestamp type integrity)

- Repository inspection found a Python type-boundary defect in the SQLite MCP approval ledger: `bool` is a subclass of `int`, so `True` / `False` were accepted as expiry and clock timestamps by `isinstance(value, (int, float))`.
- Change committed: use exact numeric type membership (`type(value) in (int, float)`) for issue expiry and approve/reject/consume clock values, preserving finite-number checks. This rejects booleans without coercion.
- Regression tests committed: boolean expiry rejection before database writes; boolean clock rejection for approve, reject and consume (both boolean values). Existing finite-number and state-transition cases remain unchanged.
- Commits: `3728db3170f153e6214e73b1da05a24b3a1d2bff` (implementation), `50e9a48ffb8be3ca0ee7048a1df0c412aa710e20` (tests).
- Runtime pytest, Ruff, mypy, dependency/security scans and application smoke tests: **not run**. GitHub connector access does not provide a local checkout or Python execution runtime. No test pass or release-readiness claim.
- Design alternatives: (1) coercion to float (rejected; preserves bool ambiguity), (2) `isinstance` (rejected; accepts bool), (3) exact int/float type plus finite check (selected; small and consistent with trace metric validation).
- Failure/recovery: invalid values fail before opening a transaction or changing a ticket. Existing SQLite transaction semantics are unchanged. This does not address clock skew across hosts or the ambiguous outcome of a remote write after timeout; consumed tickets must not be retried automatically.
- Benchmark impact: none measured; this hardens approval input validation and does not affect model task scores.
- Next: run the approval-store, binding and concurrency tests from a clean checkout, then the full local quality gate. Continue authenticated approval-decision boundary and durable audit work; do not expose approval-decision HTTP routes until identity and CSRF controls are implemented.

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

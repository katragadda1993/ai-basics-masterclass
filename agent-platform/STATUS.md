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
| Local MCP configuration registry | Implemented; tests added, execution pending | Atomic JSON, mode 0600, env-reference-only credentials, explicit tool allow-list; not yet wired to UI/host lifecycle |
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

- GitHub writes and subsequent file retrieval: verified in this run.
- MCP registry implementation and focused tests: committed; not executed.
- MCP stdio discovery/invocation and timeout tests: added, not executed.
- Full/focused tests, lint, type checks, dependency audit, clean install and smoke test: not run in this environment.
- Benchmark impact: unmeasured.
- Remaining risks: DNS rebinding/SSRF at connection time, OAuth/OS credential vault, registry-to-host lifecycle integration, UI, explicit cancellation/progress, remote acceptance tests and runtime verification.
- No release or production-readiness claim. Hosted CI remains unchanged.

## Design review (this session)

Added a local MCP server configuration registry. Compared a database-backed registry (stronger multi-user transactions but premature migration overhead), environment-only configuration (simple but weak for guided editing), and an atomic local JSON registry (selected for the single-user local-first milestone).

The registry stores environment-variable references rather than secret values, defaults servers to disabled, requires explicit per-tool allow-lists, rejects shell metacharacters in the executable field, and enforces HTTPS for remote endpoints. File replacement is atomic and uses mode 0600 on POSIX. It does not launch processes or grant access: the existing host/policy layer remains authoritative.

Endpoint URL validation is syntactic only; the future connection manager must implement destination resolution checks, private/metadata address restrictions and DNS-rebinding defenses. Registry tests cover round-trip persistence, restrictive permissions, remote plaintext HTTP rejection, invalid transport shape and shell-expression rejection. These tests were committed but not run.

Quality gate was not run because no local repository checkout/runtime is available. No test, lint, type, security or smoke result is claimed. No benchmark improvement is claimed.

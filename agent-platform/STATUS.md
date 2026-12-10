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
- Benchmark impact: unmeasured.\n- Follow-up implementation: added `/v1/mcp/servers` loopback-only configuration CRUD endpoints and API regression tests. The API explicitly does not connect servers or alter permissions.
- Remaining risks: advisory locks assume a local POSIX filesystem; registry-to-host lifecycle and UI remain absent; URL checks are syntactic and do not prevent SSRF, DNS rebinding or redirect abuse at connection time.
- No release or production-readiness claim. Hosted CI remains unchanged.

## Design review\n\nThe configuration API is deliberately separate from connection and permission APIs. Alternatives considered: (1) accept server config and auto-connect immediately, (2) expose config CRUD only, (3) expose config plus implicit tool grants. Chose (2): it avoids turning a configuration edit into process execution or permission escalation. A later lifecycle endpoint must use the allowlisted SDK adapter and an explicit approval/grant workflow.\n\nThe API checks the direct peer address and rejects non-loopback clients. This is defense in depth, not user authentication; deployments behind proxies must not blindly trust forwarded headers and should keep this management endpoint inaccessible outside the local machine.\n\n

Compared (1) SQLite transactions, (2) an in-process mutex, and (3) a POSIX advisory lock plus atomic file replacement. Chose (3) to retain the existing lightweight JSON format while preventing lost updates between multiple local processes. An in-process mutex would not protect separate workers; SQLite is preferable once registry metadata must be transactionally joined with audit and lifecycle state.

Failure cases addressed: interrupted writes leave the previous file intact; directory fsync improves rename durability; symlink substitution is rejected; concurrent writers serialize. The lock is advisory and requires cooperating processes on a local POSIX filesystem. It is not a defense against a malicious same-user process with write access to the directory.


## MCP API router registration correction (2026-12-10)

The FastAPI application now imports the MCP configuration router using a real Python newline and registers it with `app.include_router(mcp_router)`. This closes an integration gap: the route module existed, but without router registration its endpoints were not reachable through the application. Change committed as e75f643c4426ba429a3d27532aa61f9f6a0d0fdb. Runtime import, endpoint, authorization and regression tests remain unexecuted because this run has no local checkout/runtime. Do not mark the API runtime-tested until the quality gate is run.


## MCP stdio input validation hardening (2026-12-10)

- Tightened environment variable names to portable ASCII identifiers ([A-Za-z_][A-Za-z0-9_]*), preventing Unicode names from passing validation only to fail unpredictably in child-process environments.
- Added NUL-byte rejection for stdio arguments before handing them to the SDK/process layer.
- Added regression cases for non-ASCII names, valid underscore-prefixed names, and NUL-bearing arguments.
- Commits: d5b2990c123146ff19a7500c9d00d8c570426242, 1cd98537a1e2f90379c51591ad27fd22a8dee51c, 1ec44f8328f665f7020af832411ae3977f07bedb.
- Verification: changes and test source are present on GitHub. No Python runtime, lint, typing, security scan, or integration suite was executed in this run; therefore the tests are added but not marked passed.
- Benchmark impact: not measured. Remaining risk: hostname allowlisting alone does not pin DNS resolution to the actual connection and does not fully eliminate DNS-rebinding/redirect SSRF; remote transport hardening still needs transport-level egress enforcement.

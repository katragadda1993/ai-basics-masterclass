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

## Quality-gate record

- Repository baseline inspected: app currently exposes Ollama chat and SQLite task history; MCP registry remains disconnected from API/UI/host lifecycle.
- Change prepared: registry operations serialize read-modify-write across processes using an advisory lock, use atomic replacement plus directory fsync, reject symlinked registry/lock paths, normalize names case-insensitively, and reject query/fragment endpoint strings.
- Tests added: concurrent upserts, case-insensitive replacement/removal, symlink rejection, endpoint query rejection, permissions.
- Runtime tests, lint, type checks, dependency audit and smoke test: not run; no local checkout/runtime is available.
- Benchmark impact: unmeasured.
- Follow-up implementation: added `/v1/mcp/servers` loopback-only configuration CRUD endpoints and API regression tests. The API explicitly does not connect servers or alter permissions.
- Remaining risks: advisory locks assume a local POSIX filesystem; registry-to-host lifecycle and UI remain absent; URL checks are syntactic and do not prevent SSRF, DNS rebinding or redirect abuse at connection time.
- No release or production-readiness claim. Hosted CI remains unchanged.

## Design review

The configuration API is deliberately separate from connection and permission APIs. Alternatives considered: (1) accept server config and auto-connect immediately, (2) expose config CRUD only, (3) expose config plus implicit tool grants. Chose (2): it avoids turning a configuration edit into process execution or permission escalation. A later lifecycle endpoint must use the allowlisted SDK adapter and an explicit approval/grant workflow.

The API checks the direct peer address and rejects non-loopback clients. This is defense in depth, not user authentication; deployments behind proxies must not blindly trust forwarded headers and should keep this management endpoint inaccessible outside the local machine.

Compared (1) SQLite transactions, (2) an in-process mutex, and (3) a POSIX advisory lock plus atomic file replacement. Chose (3) to retain the existing lightweight JSON format while preventing lost updates between multiple local processes. An in-process mutex would not protect separate workers; SQLite is preferable once registry metadata must be transactionally joined with audit and lifecycle state.

Failure cases addressed: interrupted writes leave the previous file intact; directory fsync improves rename durability; symlink substitution is rejected; concurrent writers serialize. The lock is advisory and requires cooperating processes on a local POSIX filesystem. It is not a defense against a malicious same-user process with write access to the directory.

## MCP API router registration correction (2026-12-10)

The FastAPI application imports the MCP configuration router using a real Python newline and registers it with `app.include_router(mcp_router)`. Commit: e75f643c4426ba429a3d27532aa61f9f6a0d0fdb. Runtime import, endpoint, authorization and regression tests remain unexecuted.

## MCP stdio input validation hardening (2026-12-10)

- Tightened environment variable names to portable ASCII identifiers ([A-Za-z_][A-Za-z0-9_]*).
- Added NUL-byte rejection for stdio arguments.
- Added regression cases for non-ASCII names, valid underscore-prefixed names, and NUL-bearing arguments.
- Commits: d5b2990c123146ff19a7500c9d00d8c570426242, 1cd98537a1e2f90379c51591ad27fd22a8dee51c, 1ec44f8328f665f7020af832411ae3977f07bedb.
- Tests are committed but not executed; benchmark impact is unmeasured.
- Remaining risk: hostname allowlisting alone does not pin DNS resolution to the actual connection and does not fully eliminate DNS-rebinding/redirect SSRF.

## MCP configuration browser-origin protection (2026-12-10)

The configuration API now rejects browser-originated writes unless the Origin is loopback HTTP and its hostname matches the request Host. Requests without Origin remain supported for local CLI clients and tests. Added regression tests for hostile Origin and Origin/Host mismatch. This mitigates a browser cross-origin request path but is not authentication and does not make public deployment safe. Commits: cee37a2e4870e8e694ba449d5ed6240e760e5439, a188e90524b4c9da492614ee22ee54fed1ae1431. Runtime tests remain unexecuted; benchmark impact is unmeasured.


## MCP browser-origin port validation (2026-12-10)

A follow-up review found that comparing only the Origin hostname with Host still allowed a page served from a different loopback port to make same-host requests. The guard now compares the complete origin authority (including port) with Host and rejects credentials, paths, queries and fragments in Origin. Regression tests cover a different loopback port and malformed authorities. Commits: ab197c26a1dbfaf93737401d5004dfb5599f062b, 7776ca759b85c8f604429dba765fce80a1168dba. Runtime tests remain unexecuted; this is not authentication and does not make public exposure safe.

## MCP management peer-boundary regression (2026-12-10)

- Added a regression test proving the MCP configuration API rejects a request whose direct TCP peer is a non-loopback address, even when the request is otherwise well-formed.
- Commit: 9ec905de058f3cc20b27bbaa7ab241cf3330c44c.
- Test committed; execution remains pending because this run has repository API access but no checked-out Python runtime.
- This protects the direct-peer boundary only. Reverse proxies, authentication, lifecycle authorization and SSRF controls remain separate release requirements.


## MCP management boundary documentation review (2026-12-11)

- Clarified the implemented browser Origin policy: loopback IP literal, plain HTTP, exact authority including port, and rejection of credentials/path/query/fragment.
- Documented that direct-peer checks are not authentication and that reverse proxies must not rewrite peer identity to loopback or be treated as trusted local clients.
- Updated the operator-facing MCP configuration API guide and security model to match the implementation.
- Commits: d5c63382cf4168c02fe7784fe9d19277f20ffdd4, 9f706be45485cf8b2b89ae274c94408f0c7460c7.
- This is a documentation/security-operations improvement, not a new runtime control. No tests, lint, type checks, smoke tests or benchmark were executed in this run.
- Remaining risks: no authentication for public deployment; API registry still is not wired to MCP lifecycle/UI; direct-peer loopback alone cannot secure an incorrectly configured reverse proxy; OAuth/secret vault and full MCP acceptance suite remain outstanding.


## GitHub MCP operator guide (2026-12-11)

- Added `docs/MCP_GITHUB.md` with an upstream-server setup checklist, illustrative stdio profile, least-privilege guidance, approval boundaries and explicit credential/configuration limitations.
- Commit: 54ae6cb54244f77c423e54019524704ba7e31c21.
- The guide does not claim a GitHub MCP server is connected. It distinguishes the existing transport-independent host/SDK adapter from the not-yet-integrated registry, UI, lifecycle and secret resolution.
- Design alternatives reviewed: bundle a provider-specific integration, require operators to launch an external server, or implement generic MCP lifecycle and use GitHub as an operator-configured example. The guide follows the latter two-stage approach: no provider-specific hardcoding, and no automatic process launch from configuration.
- Failure/adversarial cases documented: untrusted advertised tool metadata, overbroad tokens, secret leakage, unrestricted egress, server/image drift, ambiguous write timeouts and unsafe retry behavior.
- Verification: file creation commit returned successfully; runtime tests, image validation, live GitHub connection, lint/type checks and smoke tests were not run. No benchmark impact measured.
- Next: wire registry entries to a lifecycle manager with OS/deployment secret resolution, explicit executable/image pinning, per-tool grant UI and local mock-server end-to-end tests before claiming live GitHub integration.

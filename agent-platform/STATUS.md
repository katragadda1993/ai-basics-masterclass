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


## MCP settings page vertical slice (2026-12-11)

- Added `/mcp`, a dependency-free browser settings page backed by the existing loopback-only configuration CRUD API.
- Supports stdio and Streamable HTTP profile fields, enabled metadata, environment-variable references and inert allowed-tool metadata; list and remove operations are included.
- Explicitly does not launch or connect servers, resolve secrets, discover capabilities or grant permissions. This prevents a configuration save from becoming arbitrary process execution or privilege escalation.
- Added `docs/MCP_SETTINGS_UI.md` and README entry.
- Commits: 5b97f1969953b9acf19d36917038050b93147281, c2feff2422ec1dbc4e0547fbecb546b8fca083f1, 2fd792e1af8295ece86c89f9a840e8330e0f6f07, fd094c01ec4aa09b7db9e32b805ce1d7bdc34583.
- Verification: GitHub accepted each file commit. Python import, UI/API browser test, JavaScript validation, pytest, Ruff, mypy and runtime smoke checks were not run; no local checkout/runtime is available in this session.
- Benchmark impact: not measured. No task success, token, latency or human-intervention comparison was run.
- Alternatives considered: (1) configuration auto-connect, rejected because saving config would execute an arbitrary command or initiate network access; (2) a form with implicit grants, rejected because discovery/configuration must not elevate permissions; (3) isolated configuration-only UI, selected.
- Failure/security review: hostile tool metadata remains untrusted; env values are not collected; browser Origin and direct peer checks remain in API; profile enabled flag is not an execution authorization. Lifecycle launch still needs executable/image pinning, secret resolver, DNS/egress controls, cancellation, durable audit and explicit per-tool grant/approval.
- Next milestone: connect this page to a separately permissioned lifecycle manager, beginning with the local mock server and negative tests for process escape, env leakage, timeout, disconnect/reconnect and catalog invalidation.


## MCP registry input validation hardening (2026-12-11)

- Tightened environment variable names and references to portable ASCII identifiers; rejects Unicode lookalikes and invalid shell/environment names.
- Added explicit stdio argument rejection for NUL bytes and line breaks.
- Rejects whitespace/control characters in HTTP endpoints and validates numeric ports, including malformed and out-of-range values.
- Added regression tests in \`tests/test_mcp_registry_validation.py\` for invalid/valid environment references, NUL/newline arguments, malformed ports and loopback HTTP.
- Commits: 3298a80a2b4d642bb90d1fc67327a063941695ef, 5c189a50cdb5da41fc9127cd72edc15188196bf9, d652312993a8ab8f956722eb52e9e32847aaac57.
- Verification: GitHub accepted commits and files were re-fetched. Tests, lint, type checks, API smoke tests and runtime validation were not executed because no local checkout/runtime is available in this run. Benchmark impact is unmeasured.
- Security limitation: syntactic endpoint validation is not an SSRF defense. The future connector must resolve and pin destination IPs, reject private/link-local/reserved ranges where applicable, revalidate redirects, and enforce outbound network policy at connection time.
- Alternatives reviewed: rely on URL parser defaults (rejected because invalid ports and controls can survive parsing); accept arbitrary Unicode env names (rejected for shell ambiguity/lookalikes); or enforce portable ASCII names and explicit port/control validation (selected).
- Failure cases considered: malformed IPv6/port authorities, newline/header injection, NUL-bearing subprocess arguments and Unicode environment-key ambiguity. No server is launched by registry writes, so these checks reduce invalid persisted state without creating a new execution surface.
- Next milestone: build lifecycle manager behind an explicit executable/host allowlist, resolve secret references outside model context, and prove local mock-server start/stop/reconnect plus denied unauthorized invocation end-to-end.



## MCP SDK boundary hardening (2026-12-11)

- Hardened the SDK adapter itself (not only the declarative registry): reject endpoint whitespace/control characters, URL query strings, malformed/out-of-range ports, stdio argument line breaks and aggregate argument vectors above 32 KiB.
- Rationale: callers can instantiate the SDK adapter without passing through the registry; validation at the process/network boundary must therefore be repeated at the point of use.
- Alternatives considered: trust registry validation (rejected: bypassable), sanitize values (rejected: silently changes operator intent), validate-and-fail-closed in the adapter (selected).
- Regression tests added for malformed HTTP authorities, query leakage, CR/LF injection and oversized argv.
- Commits: c2c7bca7a80db4c008c096dd9c750998a7618076, 8f0efa4ef84becebe1e6c1be0658de44eba74cc7.
- Verification: GitHub accepted both commits. Tests, Ruff, mypy, runtime transport smoke tests and dependency/security scans were not executed; this environment has repository API access but no checked-out project runtime.
- Benchmark impact: unmeasured. This is a defensive validation improvement, not a coding-agent capability improvement.
- Remaining risks: DNS resolution is not pinned to the validated IP; allowlisted hostnames may still require an egress proxy/IP policy. OAuth, vault-backed credentials, active lifecycle UI, progress/cancel propagation, durable audit and complete two-server MCP acceptance remain outstanding.


- Test-fixture review correction: the CR/LF cases now use actual Python newline escape sequences (rather than a literal backslash followed by a letter), so they exercise the intended rejection branch. Commit: 857e92ba9fc294039e8393a43d6738293d8448e1. Re-fetched the updated test file; execution still pending.


## Explicit MCP lifecycle manager (2026-12-11)

- Added `MCPManager` as an explicit in-process lifecycle owner for SDK connections. Configuration remains inert until an operator calls `start(name)`; disabled entries cannot start.
- At start, environment-variable references are resolved only at the connection boundary. Resolved values are not persisted or included in status; raw exception messages from an MCP server are not returned in status.
- Discovery on connection records tool/resource/prompt counts. Stop closes a connection; close attempts all tracked sessions and reports aggregate failure. Reconnect is an explicit new connection; no implicit retry after ambiguous failure.
- Added tests for discovery, start/stop, disabled-server denial, missing secret references, concurrent duplicate starts and shutdown.
- Added `docs/MCP_LIFECYCLE.md` with construction example and explicit boundary limitations.
- Commits: 52ebe5ad5024b44156a051a1c2cafd5fef70d120, 7ae378743a9d0b972385e393bf410be628169201, a7575160cc54effb3c4de47eb428e134ef2b0ab2.
- Runtime tests, Ruff, mypy, packaging and live MCP integration were not executed. Benchmark impact is unmeasured.
- Not yet wired into FastAPI/UI or MCPHost invocation routes. Lifecycle state is process-local and is lost on restart. Remote OAuth/header credential support, DNS pinning/egress enforcement and persistent lifecycle recovery remain outstanding.
- Design review: compared auto-start on registry write, API-only configuration, and explicit manager start. Chose explicit start to avoid configuration writes launching arbitrary local processes. Compared automatic reconnect with operator-controlled reconnect; chose explicit reconnect because a timed-out operation may have committed remotely. Permission grants remain a separate MCPHost concern.


## MCP host invocation deadline (2026-12-11)

- Added a configurable positive per-invocation timeout to `MCPHost` (default 60 seconds).
- Timeout cancellation is scoped around transport dispatch; caller cancellation propagates unchanged. No retry is attempted, especially for writes with ambiguous remote completion.
- Added regression tests for timeout-driven cancellation, caller cancellation propagation and invalid timeout configuration.
- Documented the timeout semantics and ambiguous-write recovery in README and `docs/MCP_LIFECYCLE.md`.
- Branch: `automation/run-11-mcp-invocation-deadlines`; commits: `a12026f5` (host), `fde40bbb` (tests), `303ca49f` (lifecycle docs), `091978c2` (README).
- Verification: repository files were re-fetched before editing and GitHub accepted all commits. Python tests, Ruff, mypy, package install, smoke tests and security scans were not run; no checked-out runtime is available. No pass result is claimed.
- Benchmark impact: unmeasured; no task-success/token/latency evaluation dataset was run.
- Alternatives considered: unbounded calls (rejected), automatic retry (rejected because remote writes may have committed), and bounded dispatch with propagated cancellation/no replay (selected).
- Remaining risks: cancellation is local transport cancellation, not proof of remote rollback; process-level worker durability and persisted run state remain unimplemented. Full MCP server integration tests and live remote-server checks remain outstanding.
- Next milestone: wire the existing registry, manager, catalog and host through an authenticated/loopback-safe lifecycle API with explicit grants, durable audit and mock-server end-to-end tests.


## MCP shutdown failure recovery (2026-12-11)

- Fixed a lifecycle state inconsistency: previously `stop()` removed a connection handle before awaiting transport shutdown. If shutdown failed, status could remain connected while the manager had lost the handle needed to retry cleanup.
- `stop()` now retains the handle on shutdown failure, records an error state using only the exception type, and removes the handle only after successful shutdown.
- Added a regression test that injects one shutdown failure, verifies the connection remains tracked and is not reported stopped, then retries cleanup successfully.
- Documented recovery semantics and the warning not to replay tool calls after ambiguous transport failure.
- Commits: `fa1decb4` (manager), `891e9156` (regression test), `3a77ef9d` (lifecycle docs).
- Verification: source/test/doc files were re-fetched before editing and GitHub accepted all three commits. Runtime pytest, Ruff, mypy, smoke tests and security scans were not executed because no repository checkout/runtime is available in this run.
- Benchmark impact: unmeasured; this is lifecycle reliability, not a measured coding-task success improvement.
- Alternatives considered: drop the handle and report an error (rejected because cleanup cannot be retried), mark stopped regardless (rejected as false state), and retain the handle until successful close (selected).
- Remaining risk: a retained connection may be partially closed; retrying shutdown is best-effort and does not prove remote work was rolled back. Manager lifecycle is still not wired to the browser UI/API and is process-local.

## Quality-gate record — 2026-12-30 (invocation-scoped audit correlation)

- Inspected the latest development branch, invocation gate, durable outbox/sink and existing regression suite before changing code.
- Added optional operation_id to MCPInvocationGate.invoke. Each invocation establishes a task-local audit context; every audit event emitted during that invocation receives the same operation ID and a deterministic unique event ID derived from the operation ID plus a monotonic per-invocation sequence. ContextVar isolation prevents concurrent asyncio invocations from sharing sequence state.
- Added regressions for operation ID propagation, unique event IDs, and invalid IDs rejected before dispatch.
- Alternatives considered: mutable gate-global operation state (rejected: concurrent calls cross-contaminate); thread-local state (insufficient for async tasks); ContextVar-scoped sequence state (selected). Caller-supplied IDs are correlation keys, not remote-tool idempotency guarantees. A new logical invocation must use a new ID; reusing an ID for a second dispatch does not make the remote MCP server idempotent.
- Changed paths: agent-platform/agent_platform/mcp/invocation.py, agent-platform/tests/test_mcp_invocation.py.
- Commits: implementation d42860990716f56542eadd25339976ffc08d8ab6; tests 9f368079554d20b6266dc76949602e713647f026.
- Verification: GitHub source inspection, writes and read-back only. No Python runtime/checkout is available through this connected repository tool; pytest, Ruff, mypy, concurrency tests and Docker smoke tests were not executed. Runtime pass count is not claimed.
- Failure cases considered: overlapping asyncio invocations, invalid caller IDs, repeated audit stages, cancellation, and audit sink retry. ContextVar scope is reset in finally, including exceptions and cancellation.
- Benchmark impact: no benchmark executed; no model, task-success, latency, token or cost improvement claimed.
- Next milestone: run the focused invocation/outbox tests in a real checkout; then implement downstream audit-consumer idempotency and process-crash reconciliation. The consumer dedupe transaction must be atomic with its own state update; the relay remains at-least-once.
## Quality-gate record — 2026-12-30 (idempotent audit enqueue)

- Inspected the current audit sink, SQLite outbox, relay, invocation gate, application composition, tests and implementation matrix before changing code.
- Added optional caller-supplied stable `event_id` and `operation_id` controls to `SQLiteAuditSink`. These identifiers are validated, excluded from the persisted payload, and passed unchanged to the outbox. Repeating the same sink call is now idempotent through the outbox primary key; reusing an event ID with changed operation/payload is rejected.
- Added regressions for stable-ID replay, payload mismatch, empty IDs and identifier collision.
- Design alternatives: random IDs on every enqueue (not retry-idempotent); derive IDs from payload (can collapse distinct legitimate events); caller-supplied stable IDs with random defaults (selected, preserving backwards compatibility). Important limitation: the invocation gate does not yet propagate one operation ID across its lifecycle audit callbacks; this change enables reliable caller-controlled retries but does not claim end-to-end invocation correlation.
- Changed paths: `agent-platform/agent_platform/mcp/audit_sink.py`, `agent-platform/tests/test_mcp_audit_sink.py`, `agent-platform/STATUS.md`.
- Verification: GitHub source inspection and write/read-back only. Python/pytest/Ruff/mypy/Docker runtime checks were not available; runtime pass count is zero verified, not zero tests passed.
- Failure cases considered: retry after sink timeout, conflicting event-ID reuse, accidental identifier collision, secret fields in payload, and outbox duplicate delivery. Outbox consumer must still deduplicate by event ID; this does not provide exactly-once delivery across an arbitrary external consumer.
- Benchmark impact: no coding benchmark executed; no task-success, latency, token or cost improvement claimed.
- Next milestone: propagate an explicit invocation ID through all gate audit events, assign deterministic per-event IDs, and add a crash/retry integration test that verifies operation correlation without re-dispatching the MCP tool.

- Follow-up correctness fix: injected MCP factory selection now checks `is not None` rather than truthiness, so a valid falsey callable is not silently replaced by the fail-closed factory. Commit: `1e6ed2e0b78d9800cdddc97f13654f30527b08ca`.

## Commit and read-back record — 2026-12-28

- Application composition: `e6492c4f37b868ba186b26193fe780770c826182`.
- Initial regression test: `c1e9cb2ba931296397e3804c3a69a749477b4e35`; module-level pytest import correction: `3b9bffec2d0793a923a283e71a1d1ab508fcd652`; inert deployment-epoch assertion replaced with an actual configured-value assertion: `2b073a816d7d326136d9cd62d675411fd2f73df3`.
- README lifecycle documentation: `1671611581d9a5c33d03761096af81d6ff43f406`.
- Implementation matrix update and escaped-newline cleanup: `ec5fddac2a35495c8e2f5eb7e32ef1d2134671d8`.
- Status record: `7bb590ee1c052b43e6a78c30305d57c0800177c0`.
- All five final file versions were fetched from GitHub after the writes; verified app registry composition, regression imports/assertions, README section, matrix capability row and absence of literal escaped-newline corruption.

## Quality-gate record — 2026-12-28 (application-owned MCP registry lifecycle)

- Re-inspected the latest default-branch state: deployment-scoped durable catalog epoch, registry lifecycle implementation, transport protocols, invocation gate, existing registry regressions, app factory and implementation matrix. The registry existed as an isolated class but was not composed by the application; callers could not obtain an app-owned registry sharing the exact catalog used by approval fingerprints.
- Integrated `MCPServerRegistry` into `create_app` via an injected `mcp_connection_factory`. The app exposes `app.state.mcp_registry` and the same `app.state.mcp_catalog` instance used by the registry. A missing factory fails closed at connection time instead of silently launching arbitrary commands or permitting arbitrary endpoints. FastAPI lifespan now closes every registered server on shutdown.
- Alternatives: (1) hardcoded stdio command allowlist (too narrow and environment-specific); (2) permissive SDK factory (unsafe); (3) explicit policy-enforcing factory injection with a fail-closed default (selected).
- Changed paths: `agent-platform/agent_platform/web/app.py`, `agent-platform/tests/test_web_app.py`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Verification: GitHub source reads, writes and read-back only. No Python checkout/runtime is exposed; pytest, Ruff, mypy and Docker smoke tests were not executed. No runtime pass count is claimed.
- Current public MCP lookup (2026-12-28): official Python SDK v2.4.1 is the current stable 2.x release; v2 is the current development line and v1 receives critical security fixes only. v2 supports Python 3.11+, stdio, Streamable HTTP, SSE and OAuth client support. Product remains pinned to v1.30.1 pending dedicated compatibility migration; this pin is a migration risk, not a long-term target. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no general coding or Linux kernel benchmark run; no task-success, latency, token or cost improvement claimed.
- Remaining risks: app still requires an operator-supplied safe factory; registry configuration is in-memory, not persisted; OAuth, resources/prompts, reconnect supervision and end-to-end two-server acceptance are incomplete. Runtime checks remain pending.
- Next: implement persistent typed MCP server configuration plus a first-party policy-enforcing stdio factory that only launches explicitly allowlisted executables inside a configured workspace. Keep remote HTTP behind explicit host/egress policy. Then run registry and application integration tests in a real checkout.
## Quality-gate record — 2026-12-28 (deployment-scoped MCP catalog epoch and app composition)

- Re-inspected the latest repository tree, current approval-restart regression, catalog persistence tests, FastAPI app factory and implementation matrix. The previous persistence implementation incremented a shared SQLite epoch for every CatalogCache construction. That correctly invalidated approvals on restart but also meant two workers joining the same deployment could invalidate each other's approvals.
- Implemented a deployment identity in the durable catalog metadata. CatalogCache now accepts an explicit deployment_epoch; a changed deployment identity rotates the durable epoch exactly once, while workers using the same identity share the epoch. Existing databases are migrated additively with ALTER TABLE; no destructive migration is used. If no identity is supplied, a process-unique identifier preserves safe single-process restart invalidation.
- Wired CatalogCache(state_path=database_path, deployment_epoch=...) into the actual FastAPI application factory and exposed it on app.state.mcp_catalog. Approval/session/catalog stores now use the same SQLite database file.
- Added regressions for same-deployment worker startup, new-deployment invalidation, invalid deployment identifiers, and app-factory composition.
- Alternatives: (1) rotate epoch on every worker construction (rejected: workers invalidate each other); (2) never rotate epoch (rejected: old approvals survive process/deployment restart); (3) deployment identity shared by workers, rotated on deployment change (selected). Operational invariant: every worker in one deployment must receive the same non-secret catalog_deployment_epoch; change it when starting a new deployment.
- Changed paths: agent-platform/agent_platform/mcp/catalog.py, agent-platform/agent_platform/web/app.py, agent-platform/tests/test_mcp_catalog_persistence.py, agent-platform/tests/test_web_app.py.
- Commits: catalog 730a6c6c74d64b350bf7f55c81f6e9f25543c002; persistence tests abe52c0e97df657ace5389ff75476b98f65251a2 and b7babfad9c592edbe9f1207b6b99a521f62369b0 (corrected stale-worker epoch assertion); app composition 1a732a5365b5e33d45c1fb64b5679ad5ea9804bc; app composition test a4fa175a8bb0d34650f21c306c15f36cdc6e0dac.
- Verification: GitHub writes succeeded. Runtime pytest, Ruff, mypy, migration execution, concurrent worker tests and Docker smoke tests were not run because this connected repository environment does not expose a Python checkout/runtime. No runtime pass count is claimed.
- Public MCP check (2026-12-28): official MCP revision 2026-07-28 defines stateless request metadata, discovery and cacheable/paginated list results; this is relevant to future registry/catalog lifecycle but does not itself replace the current v1 production adapter. See https://modelcontextprotocol.io/specification/2026-07-28 and https://modelcontextprotocol.io/specification/2026-07-28/changelog.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no model success, token, latency, cost or task pass-rate improvement claimed. This fixes the deployment-level approval freshness invariant.
- Remaining risks: the embedding deployment must configure one shared epoch value across all workers and rotate it for a new deployment. The SQLite path must be on storage with correct SQLite locking semantics; multi-host network filesystems are not certified. The web app exposes the catalog but does not yet instantiate the MCP registry/host or a production transport manager. Full MCP acceptance suite and runtime checks remain pending.
- Next: wire the catalog into MCP registry/host construction using an explicit shared deployment epoch; add concurrent worker tests and then run the focused suite in a real checkout. Do not add hosted CI. Curriculum and workflow-platform remain untouched; product is not production-ready.

## Quality-gate record — 2026-12-28 (durable MCP catalog generations)

- Re-inspected production catalog, approval store, prior A→B→A regression and implementation matrix. The existing monotonic generation was process-local and could not invalidate approval fingerprints across backend restarts or reliably detect a different worker's catalog update.
- Added optional SQLite-backed catalog state. A shared metadata epoch is incremented transactionally at backend initialization; per-server catalog digest and monotonic revision are persisted. Fingerprints bind content, revision and epoch. Restart invalidates old approvals even when rediscovered content is identical. A worker whose local catalog differs from the shared persisted digest fails closed and must rediscover.
- Alternatives: persist revision alone (rejected: no restart invalidation); random nonce on every refresh (rejected: harmless identical refreshes invalidate approvals); SQLite epoch plus per-server digest/revision (selected).
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_catalog_persistence.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `4d7e539f3ffbbf7ddd16e4f076cfb5fe7b7ad9e5`; persistence tests `e36e74c1c29b5a2b644eb59be64ed19269b233e6`; matrix update `76e78f475d21fd5daf2ccd2cf6450347b9a98201`; status update follows.
- Verification: GitHub source writes and read-back are available. No Python checkout/runtime is exposed here; pytest, Ruff, mypy, compileall and Docker smoke tests were not run. No runtime pass count is claimed.
- Current public MCP SDK lookup (2026-12-28): official Python SDK v2 docs describe stdio, Streamable HTTP and SSE transports and OAuth client support; SDK v2 is the current documentation line. Production dependency remains v1.30.1 until migration and transport/security tests pass. Sources: https://py.sdk.modelcontextprotocol.io/ and https://github.com/modelcontextprotocol/python-sdk.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no model, task-success, token, latency or cost improvement claimed.
- Remaining risks: this durable store is optional and not yet wired into the production dependency container; every worker must share the same SQLite path. The restart test covers the cache layer, while invocation-level persisted-ticket restart integration remains to be added. SQLite shared-path deployment and concurrent-worker tests still need runtime verification.
- Next: wire `CatalogCache(state_path=...)` into application composition, add invocation-level approval-ticket invalidation across restart, and run focused pytest/Ruff in a real checkout.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-28 (approval resurrection after catalog rollback)

- Re-inspected the latest production MCP catalog, invocation gate, approval store, grant-revocation regressions and prior status. Found a subtle invalidation gap: approval tickets bound to a content-only catalog hash could become valid again if a server catalog changed A→B→A before the ticket was consumed. A content digest correctly identifies current schema content, but it does not encode the intervening capability change required by the approval invalidation policy.
- Kept deterministic content identity separate from authorization freshness. CatalogCache now maintains a monotonic per-server generation that advances only when normalized catalog content changes. The policy fingerprint used by approval snapshots is SHA-256 over the content digest plus generation. Identical refreshes do not advance the generation; any actual change permanently invalidates earlier tickets even if old content is later restored.
- Added tests proving an approved ticket cannot be replayed after A→B→A, and transport receives zero calls. Existing snapshot and fingerprint APIs now return the revision-bound policy fingerprint; the underlying catalog content digest remains deterministic.
- Alternatives: content hash only (rejected: A→B→A resurrects old approvals); random nonce per refresh (rejected: invalidates approvals on harmless identical refreshes and makes behavior nondeterministic); monotonic per-server generation advanced only on content changes (selected).
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_catalog_revision_approval.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: catalog implementation `f6ae4de63b59c7884f7b115366dabfaa6e63a1c3`; regression `933b39ffc3d85d992a06ff49b32fa9efd82ce5a4`; matrix `19818104e03956ce4ff581574b1290f42bc32968`; status update follows.
- Verification: GitHub source reads, commits and subsequent read-back are available. No local checkout/runtime is exposed by the repository connector; pytest, Ruff, mypy, compileall and Docker smoke tests were not run. No runtime pass count is claimed.
- Public compatibility check (2026-12-28): official MCP Python SDK release page still lists v2.4.1 (2026-12-21) as current. SDK v2 is the stable line, speaks protocol revision 2026-07-28 and negotiates older clients; v1 is maintenance-only. Do not infer production migration from the isolated v2 probe. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed. This closes an approval-freshness edge case in the MCP security boundary.
- Remaining risks: the per-server generation is process-local; production catalog persistence/restart semantics must preserve its generation or rotate a durable server epoch on startup. Catalog refresh and approval dispatch still need cross-process consistency if multiple backend workers share a catalog. Runtime regression tests and full MCP integration acceptance remain mandatory.
- Next: persist the catalog generation/epoch alongside catalog fingerprints and test restart/worker invalidation; then execute `pytest -q tests/test_mcp_catalog_revision_approval.py tests/test_mcp_invocation.py tests/test_mcp_grant_revocation.py` and Ruff in a real checkout. Continue connecting the catalog cache to actual MCP lifecycle discovery.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; no production-readiness claim.



## Quality-gate record — 2026-12-27 (grant callback type-contract drift)

- Re-inspected the latest MCP invocation implementation, grant-revocation tests, status and implementation matrix. Found a small but meaningful contract drift: `_has_grant` correctly accepted only the literal boolean `True`, and the status/matrix described the callback as untrusted `object`, but the public `GrantCheck` alias still advertised `bool`. That annotation could encourage adapters to hide unsafe truthy values through coercion or obscure the actual runtime trust boundary.
- Changed only the callback return annotation to `object`; runtime enforcement remains strict identity with `True`. No authorization behavior was weakened.
- Alternatives: keep `bool` (rejected: misrepresents the external trust boundary); coerce callback results with `bool(...)` (rejected: turns truthy untrusted values into grants); accept `object` and enforce literal `True` at runtime (selected).
- Changed paths: `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Implementation commit: `9a11dcb4680de53df3c7b55875b247f5f7bde77d`. Matrix and status updates are committed separately below.
- Verification: current GitHub source was fetched; the edit was applied against its exact blob SHA. Runtime pytest, Ruff, mypy and py_compile were not run because the connected repository interface does not expose a checkout/runtime. GitHub read-back remains the available verification. No test pass count is claimed.
- Public compatibility check (2026-12-27): official MCP Python SDK release page lists v2.4.1 (2026-12-21) as current; SDK v2 is stable and v1 maintenance-only. Keep the product's v1.30.1 pin until its own transport/security compatibility suite is executed; the isolated v2.4.1 experiment is not evidence of production migration. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/migration/.
- Benchmark impact: no coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed. This correction improves interface truthfulness, not measured agent performance.
- Remaining risks: a grant revoked after the remote call begins cannot retract an in-flight operation; callback storage must provide a current, thread/process-safe authorization view. The local test suite, mock/GitHub MCP integration suite, and full provider capability contract suite remain unexecuted in this environment.
- Next: run `pytest -q tests/test_mcp_grant_revocation.py tests/test_mcp_invocation.py` and `ruff check agent_platform/mcp/invocation.py` in a real checkout, then define and test a versioned grant-provider consistency/dispatch lease contract if cross-process revocation is required.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; no production-readiness claim.
## Quality-gate record — 2026-12-27 (grant revalidation inside scheduled MCP dispatch)

- Inspected the current invocation gate and grant-revocation regressions. The gate rechecked the grant before calling connection_for, but then passed a coroutine to asyncio.wait_for, which schedules it as a task. A synchronous connection lookup could revoke the grant after the preflight check and before the scheduled transport coroutine began.
- Added a final grant check inside the coroutine scheduled by wait_for, immediately before entering the transport coroutine. Added a private _GrantRevoked exception so a remote transport's own PermissionError is recorded as a transport failure, not misreported as a local authorization denial.
- Added regressions for revocation during connection lookup and for remote PermissionError classification. Existing post-audit revocation regression remains.
- Alternatives: keep the preflight-only check (rejected: scheduling/lookup gap); hold a broad lock for the full remote operation (rejected: unnecessarily blocks revocation during long calls and requires all grant writers to share that lock); revalidate within the scheduled dispatch coroutine (selected).
- Changed paths: agent-platform/agent_platform/mcp/invocation.py, agent-platform/tests/test_mcp_grant_revocation.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Commits: implementation 7047c0ab5e96c1214a819be378fa7c09ee9e6037; grant-race regression 3ed3ab91aa31e7df19ced98fa0aa8ca851b3f8fb; exception classification d1c8a2276dc893f0d97427c4f5c732bc0cdd43c0; transport-error regression d63c470ba9e4a62fdde072844df842fcf912deef; matrix cf785ccc16d649415e04a508d784e566781950dc.
- Public protocol check (2026-12-27): official MCP protocol remains 2026-07-28, with stateless request handling, per-request protocol metadata, optional server/discover, cacheable deterministic list responses and explicit pagination. Official Python SDK v2.4.1 remains latest, released 2026-12-21; it supports the 2026-07-28 protocol. v1 remains maintenance-only. Sources: https://modelcontextprotocol.io/specification/2026-07-28 ; https://github.com/modelcontextprotocol/python-sdk/releases ; https://py.sdk.modelcontextprotocol.io/v2/.
- Verification: GitHub source updates and subsequent read-back are the available checks. Local pytest, Ruff, mypy, package install, MCP integration and Docker smoke tests were not run; no runtime pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no model, token, latency or task-success improvement claimed.
- Remaining risk: a permission revoked after the remote request has actually started cannot retract an in-flight external operation. Its side-effect status must remain unknown until the server response/audit is reconciled. The grant provider also needs a documented concurrency contract for cross-thread or cross-process revocation.
- Next: execute pytest -q tests/test_mcp_grant_revocation.py tests/test_mcp_invocation.py in a real checkout, then define a versioned grant-provider/dispatch lease contract if the grant source is concurrently mutable outside the event loop. Continue the mock plus GitHub MCP acceptance suite and provider contract work.
- No hosted CI; curriculum and workflow-platform prototype unchanged; no production-readiness claim.

## Quality-gate record — 2026-12-23 (MCP Python SDK maintenance pin)

- Inspected current `main` directly. The actual `agent-platform/pyproject.toml` still pinned `mcp==1.30.0`, despite the README's earlier statement that the project was on the 1.30.1 maintenance line. This was a dependency/documentation drift.
- Verified the official MCP Python SDK release page: v1.30.1 is the current v1 maintenance release and includes issuer-bound stored OAuth tokens, generic internal errors for unexpected server exceptions, bounded logging, stricter collection validation and cancellation-race handling. The v2 line is current overall but is a major rework; v1 remains maintained. Source: https://github.com/modelcontextprotocol/python-sdk/releases (checked 2026-12-23).
- Updated only the direct dependency pin from `mcp==1.30.0` to `mcp==1.30.1`. Kept v1 intentionally: the existing legacy Streamable HTTP adapter depends on v1 redirect semantics; migration to v2 requires a separately tested transport compatibility change.
- Alternatives: jump to v2 now (rejected: breaking SDK and HTTP stack changes without a migration test matrix); retain stale 1.30.0 (rejected: misses the current v1 maintenance fixes); apply v1.30.1 as a focused maintenance update (selected).
- Changed paths: `agent-platform/pyproject.toml`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: dependency pin `66824263bb1ce3696046af5becd7e670d30bfb4a`; implementation matrix `86103cb79a8025e775a8a5d055df323e46fe992d`; status update pending read-back.
- Verification: public official release lookup, GitHub source fetch, update and subsequent read-back are the available checks. No local Python environment is exposed by the repository connector; dependency resolution, pytest, Ruff, mypy and runtime MCP integration tests were not run. No pass count is claimed.
- Security caveat: this upgrades the SDK dependency only. It does not make the experimental stateless HTTP adapter production-ready, configure GitHub credentials, or provide OAuth integration in this application.
- Benchmark impact: no coding/kernel benchmark executed; no quality, latency, token or cost improvement claimed.
- Next: generate a reproducible transitive lockfile from a clean Python 3.11+ environment, then execute the focused MCP invocation, approval and transport tests. Also validate the currently fixed official reference server packages before recommending them: filesystem `2.5.0` and Git `2026.12.18` contain fixes for vulnerabilities disclosed in the 2026-12-18 reference-server release. Source: https://github.com/modelcontextprotocol/servers/releases.
- No hosted CI; no curriculum or `workflow-platform/` prototype changes; no production-readiness claim.

## Quality-gate record — 2026-12-22 (bounded MCP approval inbox query)

- Re-inspected the latest approval store, inbox regression tests and implementation matrix. The operator-scoped inbox loaded every matching pending row into memory with no upper bound; an untrusted or high-volume tool source could grow the response and operator memory footprint without limit.
- Added a validated `limit` parameter (default 100, hard maximum 500) and applied SQL `LIMIT` after operator/state/expiry filtering and deterministic expiry ordering. Boolean, fractional, non-integer, zero, negative and over-cap values fail closed.
- Alternatives: unbounded query (rejected: resource-exhaustion risk); arbitrary offset pagination (deferred: unstable under concurrent inserts and decisions); bounded first-page query (selected as smallest safe API foundation; keyset pagination belongs in the authenticated API contract).
- Added tests for deterministic expiry ordering, bounded result count and invalid page limits. Tests are authored, not executed.
- Changed paths: `agent-platform/agent_platform/mcp/approval_store.py`, `agent-platform/tests/test_mcp_approval_inbox.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: store `eada1373e1cbe4129f38c2157883e22acd3a539e`; tests `280dc87b72a0e3e72b65db7ed32c68c32e69b89f`; matrix `12b879f3200fdd1e8bdfbc6a38b86c0b76beb6c1`; status committed separately below.
- Verification: GitHub source updates succeeded; local pytest, Ruff, mypy, smoke tests and MCP integration tests were not run because this connector provides repository operations but no checkout/runtime. No pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark run; no task-success, token, latency or cost improvement claimed. This is a bounded-resource improvement to the approval-inbox persistence layer.
- Remaining risks: no cursor-based pagination or authenticated HTTP/CSRF endpoint; returned ticket IDs must remain operator-only and never enter model context. Approval decisions still need end-to-end binding to the invocation gate and audit trail.
- Current protocol/security review: MCP 2026-07-28 Streamable HTTP is stateless, uses per-request POST with JSON or request-scoped SSE, and requires careful protocol-version metadata and Origin protection. Official server release v2.9.0 (2026-12-18) fixed filesystem and Git server vulnerabilities; filesystem 2.5.0 and git 2026.12.18 are the corrected versions. Sources: https://modelcontextprotocol.org/specification/2026-07-28/basic/transports/streamable-http ; https://modelcontextprotocol.org/specification/2026-07-28/changelog ; https://github.com/modelcontextprotocol/servers/releases.
- Next: add stable keyset pagination and the authenticated approval API with CSRF protection, then run the full approval regression suite in a local checkout. No hosted CI; curriculum and `workflow-platform/` prototype unchanged; not production-ready.

## Quality-gate record — 2026-12-22 (approval timestamp recursion fix)

- Re-inspected the latest approval store and regression tests. Found a blocking defect in `_timestamp`: it called itself recursively instead of selecting the wall clock when `now` was omitted. Every approval issue/approve/reject/consume operation would therefore fail with recursion rather than validate an expiry timestamp.
- Fixed the default to use `time.time()` only when `now is None`; explicit values still reject booleans, non-numbers and non-finite timestamps.
- Added a regression covering default wall-clock selection, finite integer/fractional timestamps and an approval issued with the default clock.
- Alternatives: remove timestamp injection (rejected: breaks deterministic expiry tests); catch recursion exceptions (rejected: masks a programming defect); restore the intended wall-clock fallback and keep strict validation (selected).
- Changed paths: `agent-platform/agent_platform/mcp/approval_store.py`, `agent-platform/tests/test_mcp_approval_binding_regressions.py`.
- Commits: source `e1b05f628ca9b42a4af558f61120007ed4822352`; regression `cbe9bdee2d4992d7b4d05b9c3e17bbc1d7223475`.
- Verification: GitHub source update succeeded. Runtime pytest/Ruff/mypy were not available through this connector; no test pass count claimed. GitHub read-back is the next check.
- Benchmark impact: no coding benchmark run. This restores basic approval-store operability; task-success, token, latency and cost gains are unmeasured.
- Remaining risks: the prior timestamp regressions were authored but had not been executed, which is why this defect escaped. Full local test suite and MCP transport acceptance tests remain mandatory.
- Next: run `pytest tests/test_mcp_approval_binding_regressions.py tests/test_mcp_invocation.py` in a real checkout, then integrate authenticated approval inbox actions. No hosted CI; no curriculum/prototype changes; not production-ready.

## Quality-gate record — 2026-12-22 (MCP inferred mutation risk floor)

- Re-inspected catalog classifier and tests. Common mutation verbs (create/update/upload/comment/close) were not covered by the consequential-action floor, so a mistaken operator read override could bypass write approval.
- Added inferred-write minimum risk for those verbs. Operators may raise but not lower inferred risk; destructive/publish/send/merge actions remain consequential.
- Alternatives: trust overrides (rejected); classify all tools consequential (rejected); enforce conservative inferred minimums while preserving explicit higher risk (selected).
- Added parameterized regressions for create_issue, update_file, upload_document, delete_file, merge_pull_request and send_message. Tests authored, not executed.
- Changed paths: catalog.py, tests/test_mcp_invocation.py, IMPLEMENTATION-MATRIX.md, STATUS.md under agent-platform/.
- Commits: source d2009eed42c81902dc5fae439bc219d9da084eea; tests f6af797560703e9a54b5bcffd76fa2f40f5ebb0c; matrix 9065580933ee0ca8dcf0a74ddcd58fe62172384c.
- Verification: GitHub updates/read-back only. No Python checkout/runtime is available through this interface; pytest/Ruff/mypy/MCP integration tests not run. No pass count claimed.
- Current public spec review: MCP 2026-07-28 uses stateless Streamable HTTP POST, request-scoped JSON/SSE, routing/version headers, cache hints and hardened OAuth resource/audience validation. Current adapter remains experimental. References: https://modelcontextprotocol.org/specification/2026-07-28/basic/transports/streamable-http ; https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization/security-considerations ; https://modelcontextprotocol.org/specification/2026-07-28/changelog.
- Benchmark impact: no coding/kernel benchmark run; no token/latency/task-success improvement claimed.
- Risks: name heuristics cannot classify every side effect; approval inbox, official GitHub MCP connection, remote egress enforcement, current-spec transport integration and runtime acceptance tests remain incomplete.
- Next: execute tests in a real checkout, then bind authenticated approval inbox actions to invocation and replace heuristics with operator-reviewed policy metadata plus conservative defaults. No hosted CI; curriculum and workflow-platform prototype untouched; not production-ready.

## Quality-gate record — 2026-12-22 (MCP destructive annotation approval floor)

- Re-inspected the latest repository commits, MCP invocation gate, approval store, catalog risk classifier and existing invocation regression suite. Found a gap: a server-supplied MCP `annotations.destructiveHint=true` did not raise the risk floor when an operator risk override classified the tool as `read`. A destructive tool could therefore be made approval-free by a mistaken low-risk override.
- Updated catalog classification so a positive destructive hint raises minimum risk to `consequential`. The hint is never trusted to grant access: `readOnlyHint` cannot lower operator-configured `write` or `consequential` risk. Unknown tools still default to write.
- Added two regressions: destructive hint cannot be downgraded by a read override; read-only hint cannot downgrade an explicit write classification.
- Alternatives: trust the MCP readOnlyHint (rejected: server metadata is untrusted); ignore all annotations (rejected: misses an explicit destructive signal); use destructiveHint only as a one-way risk escalation (selected).
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_invocation.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `d041d1c4576e117ca170e987c8704114042a2a4c`; regression tests `4ed9398a67adb089b814511d5129d34526a5f622`; matrix `2639f34cd488f86640d1d9c30e454589e442e237`; status record committed separately.
- Verification: GitHub source writes and read-back only. No local checkout/runtime was exposed by the connected repository interface; pytest, Ruff, mypy and MCP integration tests were not run. No test pass count is claimed.
- Protocol review: official MCP 2026-07-28 defines server tool annotations as hints and recommends human control for tool invocations. The new behavior treats destructiveHint as a conservative floor, not as authorization. Current Streamable HTTP is stateless and uses request-scoped POST JSON/SSE; this repository's SDK-v1 production adapter and SDK-v2 experimental adapter remain separate. Sources: https://modelcontextprotocol.org/specification/2026-07-28/server/tools ; https://modelcontextprotocol.org/specification/2026-07-28/basic/transports/streamable-http ; https://modelcontextprotocol.org/specification/2026-07-28/changelog.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no token, latency, task-success or cost improvement claimed. This closes a policy downgrade path in MCP catalog classification.
- Remaining risks: tool-name heuristics and annotations are not sufficient to classify all external side effects. Unknown tools default to write, but operator policy still needs explicit review. The approval inbox, durable audit transaction, current-spec production transport and remote egress enforcement remain incomplete. Runtime tests remain pending.
- Next milestone: extend risk classification tests across create/update/send/publish/deploy/delete/merge actions and connect the authenticated approval inbox to the invocation gate; then execute the MCP fixture acceptance suite in a real checkout.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-22 (strict provider capability probe registration)

- Re-inspected the current provider capability vocabulary, probe runner, probe tests and product status. Found that an adapter typo or unsupported feature name was accepted by the runner, included in observations, then silently omitted by `profile_from_probe`, leaving the profile field at unknown without a registration error.
- Exported immutable `SUPPORTED_FEATURES` from `provider_capabilities.py`; the runner now rejects unknown/empty/non-string feature names and non-callable probe entries before launching any coroutine.
- Added regression tests for a misspelled feature key and a non-callable probe. Existing tri-state behavior remains: supported/unsupported require an explicit Boolean result; timeout/error/ambiguous values remain unknown.
- Alternatives: silently ignore unknown keys (rejected: hides adapter defects); map them to an arbitrary new profile field (rejected: violates the fixed interoperable schema); reject invalid registrations before execution (selected).
- Changed paths: `agent-platform/agent_platform/provider_capabilities.py`, `agent-platform/agent_platform/capability_probe.py`, `agent-platform/tests/test_capability_probe.py`, `agent-platform/docs/CAPABILITY_PROBES.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: capability vocabulary `a075f72eb7f9212426bc3b8257fe2d5078e1e022`; runner `99259c02c51264cb837020147e6cd288dfc8ce4f`; regression tests `4c9e6675c3e712301231f2f1c6f05cef51026628`; docs/matrix/status committed separately below.
- Verification: GitHub source updates succeeded; runtime tests, Ruff, mypy, package install and MCP integration tests were not run because no repository checkout/runtime is exposed through the connected repository interface. No pass count is claimed.
- Benchmark impact: no model or repository task benchmark executed. This improves probe configuration correctness and prevents silent capability-profile omissions; no model quality, token, latency or task-success improvement is claimed.
- Remaining risks: adapters still need provider-specific synthetic probes and actual model runs; unknown results are not evidence of unsupported behavior. The MCP write approval boundary and local GitHub-shaped fixture remain separate from the official GitHub MCP integration.
- Current public protocol review: the official MCP specification dated 2026-07-28 defines stateless Streamable HTTP requests, per-request metadata/routing headers and JSON or request-scoped SSE responses; its compatibility requirements materially differ from the older session-based SDK-v1 adapter. See https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning and https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx.
- Next milestone: execute the focused capability/provider contract tests in a local checkout, then add an adapter-level Ollama synthetic capability probe and mock provider protocol tests without introducing repository or prompt data into probes.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-21 (MCP connection lookup audit coverage)

- Re-inspected the current MCP invocation gate, regression suite and implementation matrix. Found that `connection_for(server_id)` ran immediately before the guarded transport call. If the connection registry failed during startup, reconnect or lookup, the exception bypassed the invocation audit path entirely.
- Moved connection resolution inside the existing guarded region. Lookup failures now produce a `failed` audit event with `side_effect_status="unknown"` for writes; approval remains consumed and is not replayable.
- Added a regression test covering a failing connection lookup after a valid single-use write approval, expected audit ordering, unknown side-effect status and replay denial.
- Alternatives: audit only after a transport object is returned (rejected: leaves registry failures invisible); classify lookup failure as no side effect (rejected: registry/transport code can fail after partial initialization and cannot prove the remote outcome); guard lookup and preserve conservative unknown status (selected).
- Changed paths: `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/tests/test_mcp_invocation.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `60316c33f0f7e554ffa1b34e8f994e9ed1215dd9`; regression test `61f1914927db4b689dce44e9b0cebe7d4c469d26`; matrix `81fd851b25cf78932beb6da116b329af1ba5e01a`; status update follows.
- Verification: GitHub source writes and subsequent read-back are available; no local checkout/runtime was exposed, so pytest, Ruff, mypy and end-to-end MCP integration tests were not run. No pass count is claimed.
- Benchmark impact: no model or coding benchmark executed. This closes an audit visibility gap in MCP connection startup/reconnect failures; no task-success, token, latency or cost improvement is claimed.
- Remaining risks: connector lookup exceptions are now audited, but a process crash between remote dispatch and outcome persistence can still leave the side-effect status unknown. The real transport lifecycle/reconnect integration tests remain outstanding.
- Next milestone: run the focused invocation suite in a local checkout, then test connection lifecycle failure and reconnect against mock stdio and Streamable HTTP MCP servers.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-21 (MCP invocation deadline configuration)

- Re-inspected the latest invocation gate, approval tests and implementation matrix. The invocation timeout rejected values less than or equal to zero but accepted NaN, infinity, booleans and arbitrarily large finite values. NaN bypasses a simple less-than check; extreme deadlines can effectively disable the intended bound.
- Hardened constructor validation: timeout must be a non-Boolean int/float, finite, strictly positive and at most 300 seconds. The existing 60-second default remains unchanged; timeout/cancellation audit behavior and the "unknown" side-effect outcome for interrupted writes are unchanged.
- Added regression cases for zero, negative, NaN, positive/negative infinity, Boolean and string values, plus acceptance of the documented 300-second upper bound.
- Alternatives: keep positivity-only validation (rejected: NaN/infinity bypass or neutralize the bound); allow unbounded finite deadlines (rejected: configuration can defeat bounded execution); enforce finite positive deadlines with a 300-second cap (selected).
- Changed paths: `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/tests/test_mcp_invocation.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: source `a6b701535f1922694e2160e7e11823f4f465a390`; test `d22955df7911b7e24fa2b010f74bc9dbb952f47b`; matrix `cb357aaf8d5f738e8e913d9921b7f36f9ea4c9f9`; status update follows.
- Verification: GitHub fetch/update/read-back only. No local checkout or Python runtime was available through the connected repository interface; pytest, Ruff, mypy and integration tests were not run. No pass count is claimed.
- Benchmark impact: no benchmark executed. The change prevents configuration values from bypassing the invocation deadline; no model-quality, task-success, token, latency or cost improvement is claimed.
- Remaining risks: this is configuration validation, not proof of hard real-time cancellation for every MCP transport. Remote write outcomes can remain unknown after timeout/cancellation; approval stays consumed and automatic replay remains prohibited.
- Next milestone: execute the focused invocation tests in a real checkout, then continue with a real MCP transport fixture proving approval/timeout behavior end-to-end. Keep provider protocol tests and current MCP compatibility work in scope.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-21 (Responses stream orphan-delta rejection)

- Re-inspected the latest provider stream assembler, its regression tests, provider documentation and capability matrix. Found that forward comparison checked deltas only while walking completed output items. Extra text or function-argument deltas at indices absent from the completed response were silently ignored.
- Hardened `assemble_responses_stream()` with reverse validation: every text delta must point to an existing assistant message output item and an existing `output_text` content part; every argument delta must point to an existing function-call output item. Orphaned fragments and fragments attached to the wrong output kind now fail closed.
- Added four parameterized negative cases: unknown tool output index, unknown text output index, argument delta attached to a message, and text delta attached to a missing content part.
- Alternatives: trust final-envelope forward comparison only (rejected: orphan deltas escape validation); discard unknown fragments (rejected: hides provider/protocol corruption and complicates trace diagnosis); validate both directions against the completed envelope (selected).
- Changed paths: `agent-platform/agent_platform/provider_contracts.py`, `agent-platform/tests/test_provider_contracts.py`, `agent-platform/docs/PROVIDER_CONTRACTS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: source `a58a0b0714768f726caafd5517eafbfa2b5772e6`; tests `c3cd2ffeed79f72677d826a0cc5306769772c5d7`; docs/matrix/status updates follow.
- Verification: GitHub fetch/update/read-back only. No local checkout or Python runtime was available through the connected repository interface; pytest, Ruff, mypy, install, and provider integration tests were not run. No automated pass count is claimed.
- Benchmark impact: no benchmark executed. The change closes an ignored-fragment protocol gap before tool dispatch; no model accuracy, task-success, token, latency or cost improvement is claimed.
- Remaining risks: this function consumes already-decoded event objects; SSE byte/time limits, event ordering and transport cancellation remain transport responsibilities. It still needs execution through the local quality gate and integration with a live/mock Responses provider.
- Next milestone: run the provider-contract tests in a checked-out Python environment, then wire decoded stream events into the agent loop while retaining exact tool-call ID association and the MCP approval gate.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-20 (SDK-v1 MCP DNS rebinding fail-closed boundary)

- Re-inspected the current SDK-v1 HTTP adapter, stateless adapter, endpoint tests, protocol compatibility notes and implementation matrix. The SDK-v1 path still accepted ordinary DNS names after checking only an exact hostname allowlist. That does not pin the resolved destination and leaves a DNS-rebinding gap.
- The SDK-v1 adapter now rejects DNS-name endpoints unconditionally. It continues to allow literal loopback HTTP for local fixtures and explicitly allowlisted private HTTPS IP literals, subject to deployment egress controls. This is intentionally stricter than the stateless adapter, which separately requires an explicitly configured trusted egress proxy for DNS-name endpoints.
- Updated regression coverage: DNS-name endpoint rejection, use of an explicitly allowlisted private IP for the structural adapter contract, and pathless private-IP URL validation. Existing rejection tests for URL user-info, query/fragment, special-use IPs, non-loopback cleartext, HTTPS loopback and header injection remain.
- Alternatives: retain hostname allowlisting only (rejected: does not prevent DNS rebinding); attempt a custom SDK-v1 transport without verifying a supported socket hook (rejected: could imply pinning without enforcing it); fail closed for DNS names on SDK-v1 and reserve remote DNS use for the separate proxy-enforced stateless path (selected).
- Changed paths: agent-platform/agent_platform/mcp/http_client.py, agent-platform/tests/test_mcp_http_client.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/docs/MCP_PROTOCOL_COMPATIBILITY.md, agent-platform/STATUS.md.
- Commits: source d40d7522554687cc3f68595a600d92fc16393fb4; tests 589c91fd25cf7142fbdfe4d9910f6f9431e6323d; matrix 07648d9bdf4257ba3cbaf5348ace9037ddc7ad75; compatibility notes 11069a48a934203232769385369b9aab2f8fb64c; status update follows.
- Verification: GitHub writes succeeded. No local Python checkout/runtime was available through the connected repository interface, so pytest, Ruff, mypy, package install and live DNS-rebinding tests were not executed. No automated pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed. This narrows the remote MCP endpoint attack surface but may reduce SDK-v1 connectivity for DNS-hosted services; no model-quality, token, latency or task-success improvement is claimed.
- Remaining risks: literal private IP endpoints still depend on deployment egress policy; the stateless proxy is only as safe as its independently configured destination-IP and redirect enforcement; no socket-level DNS pinning or live rebinding test was run. The SDK-v1 adapter remains experimental and should not be exposed to arbitrary remote endpoints.
- Public protocol review: the current official MCP 2026-07-28 Streamable HTTP spec describes POST-only request messages with request-scoped JSON/SSE responses and no protocol-level sessions; the separate stateless adapter remains experimental. Sources: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx and https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx.
- Next milestone: add controlled resolver/proxy integration tests proving resolved-IP allow/deny and redirect policy, then decide whether to migrate the SDK-v1 adapter to a supported SDK-v2 custom transport hook. Continue MCP approval-boundary tests and provider contract execution.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (streamed tool-call cardinality bound)

- Re-inspected the provider contract, streaming tests, documentation and implementation matrix. The stream assembler bounded chunk count, content size and per-call argument size, but did not cap the number of distinct tool-call indices. A malformed provider could therefore return many tiny calls within the chunk budget and amplify downstream validation/approval work.
- Added a positive-integer `max_tool_calls` budget (default 128) and fail-closed rejection before allocating a new call state once the limit is reached. Existing per-call argument and aggregate content limits remain unchanged.
- Added a regression test for three calls against a two-call budget; updated provider contract documentation and the implementation matrix.
- Alternatives: rely only on max_chunks (rejected: one chunk can contain a large tool_calls array); rely on argument/content budgets (rejected: tiny calls still amplify dispatch); cap unique tool-call indices explicitly (selected).
- Changed paths: `agent-platform/agent_platform/provider_contracts.py`, `agent-platform/tests/test_provider_contracts.py`, `agent-platform/docs/PROVIDER_CONTRACTS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: source `f699ea75aadc9947a9b670a8f91255012fa734d7`; test `b98235a527063f8cd7e5913d67493e76322f33d8`; docs `9052c186e785b49f7d971318f9f2a3f89db6eb48`; matrix `26a8bb1b05a5a7e75e30d59dee76fb2521cdba24`; status update follows.
- Verification: GitHub source writes succeeded. pytest, Ruff, mypy, package install and provider smoke tests were not executed because no local checkout/runtime was available through the repository connector. No automated pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed. This bounds model-controlled tool-call fan-out before orchestration; no model quality, token, latency or task-success improvement is claimed.
- Remaining risks: decoded chunk lists are materialized before this function receives them; SSE byte/time limits must be enforced by the transport. A mock provider adapter and continuation-after-tool-results integration test remain outstanding. Responses API event parsing is not implemented.
- Current public protocol review: the official MCP revision `2026-07-28` is stateless for Streamable HTTP, removes protocol sessions and standalone GET streams, and requires per-POST metadata/routing headers plus request-scoped JSON/SSE responses. Keep this separate from the legacy SDK-v1 transport until the stateless adapter passes end-to-end interoperability. Sources: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx and https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx.
- Next milestone: add a mock provider adapter that consumes bounded decoded chunks, dispatches through the existing schema/grant/approval gate, associates tool results by exact call ID and resumes the assistant turn; then execute the local quality gate. Keep DNS-pinning remediation as a parallel MCP security blocker.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (complete diagnostic-record redaction)

- Re-inspected the current diagnostic serializer and tests. The previous serializer redacted only `metadata`; stage, outcome, provider_id and model_id were serialized unchanged. These fields can be populated from adapter configuration and could accidentally contain URL userinfo or credential-like strings.
- Changed `DiagnosticTrace.to_dict()` to redact the complete serialized record after normalizing the failure enum. The returned object shape is preserved and unsupported/non-JSON values remain bounded by the existing redactor.
- Added a regression test with credential-bearing values in stage, outcome, provider_id and model_id; the test asserts the secret substrings are absent while the non-secret hostname remains.
- Changed paths: `agent-platform/agent_platform/diagnostics.py`, `agent-platform/tests/test_diagnostics.py`, `agent-platform/STATUS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `543bcc2468360ca1fa19508f7d59987b8bfaaf15`; regression test `d960ebac8391a8b2b2dc777786f61abf790e538f`; status/matrix updates follow.
- Verification: GitHub writes succeeded. Runtime pytest, Ruff, mypy and package smoke tests were not available in this run; no automated pass count is claimed.
- Security trade-off: redacting the full record may redact benign strings that resemble credentials; this is intentionally fail-closed for diagnostic export. It does not replace structured secret references or logging-layer redaction.
- Benchmark impact: no benchmark executed. This closes a diagnostic data-leak path and improves trustworthiness of future sanitized traces; no model quality or token-efficiency gain is claimed.
- Next: instrument provider normalization to emit these trace records and add mocked tool-call/streaming contract tests; separately continue DNS-pinned MCP transport work.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.



## Quality-gate record — 2026-12-19 (MCP HTTP special-use IP destination guard)

- Re-inspected the latest HTTP SDK adapter, endpoint-policy tests, registry and implementation matrix. The existing exact hostname allowlist still accepted explicitly allowlisted special-use IP literals, including link-local metadata destinations such as 169.254.169.254.
- Hardened `validate_http_endpoint` to reject IP literals that are link-local, multicast, unspecified or reserved, and to reject HTTPS loopback literals. Literal loopback HTTP remains available for local mock servers. Explicitly allowlisted RFC1918/ULA HTTPS endpoints remain usable for organization-hosted MCP services.
- Added regression cases for IPv4 link-local metadata, multicast, unspecified, broadcast/reserved and IPv6 special-use addresses; HTTPS loopback rejection; and explicitly allowlisted private HTTPS endpoint compatibility.
- Alternatives: block all private addresses (rejected: breaks intentionally configured private enterprise MCP endpoints); trust the host allowlist alone (rejected: a mistaken grant can expose metadata/special-use destinations); reject special-use literals while preserving explicitly allowlisted private network endpoints (selected).
- Security limitation: DNS hostnames are not resolved/pinned by this adapter. Exact host allowlisting is not sufficient against DNS rebinding or a hostname resolving to a special-use address. Deployment-level egress controls and connection-time DNS/IP pinning remain required; this change does not claim complete SSRF protection.
- Changed paths: `agent-platform/agent_platform/mcp/http_client.py`, `agent-platform/tests/test_mcp_http_client.py`, `agent-platform/STATUS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `17d7f3a9b10c24aecde1abd8b8971d0063a0c7e1`; regression tests `abb66608fcc1c75f6def4d26940d3989b6e0fd72`; status and matrix updates follow in this run.
- Verification: GitHub source/test writes succeeded. Local pytest, Ruff, mypy, package install, DNS-rebinding tests, egress tests, dependency/secret scans and live MCP smoke tests were NOT run because no local repository runtime is exposed in this session. No automated test pass count is claimed.
- Benchmark impact: no coding or Linux kernel benchmark executed; no accuracy, latency, token or cost claims. This adds fail-closed checks for special-use IP literals only.
- Next: implement a policy-enforcing HTTP transport/factory that resolves DNS once, rejects disallowed resolved addresses and pins the selected address for the connection while preserving TLS SNI/Host validation; add rebinding and redirect tests. Keep the stateless 2026-07-28 adapter separate from the legacy SDK v1 transport until end-to-end compatibility is verified.
- Public MCP review on 2026-12-19: official current specification remains 2026-07-28; its stateless Streamable HTTP request metadata, discovery and auth changes must not be conflated with this SDK v1 adapter. Official security guidance explicitly places sandboxing and consent responsibilities on clients. Sources: https://modelcontextprotocol.io/specification/2026-07-28/basic and https://modelcontextprotocol.org/docs/2026-07-28/tutorials/security/security_best_practices.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (stateless MCP endpoint parity)

- Inspected the latest SDK-v1 HTTP adapter, the separate 2026-07-28 stateless HTTPX adapter, their regression tests and the implementation matrix before editing.
- Found a policy gap: the stateless adapter enforced exact host grants and cleartext-loopback-only rules, but did not reject special-use IP literals when explicitly allowlisted. This left that transport weaker than the SDK-v1 adapter.
- Applied equivalent checks for link-local, multicast, unspecified, reserved and IPv4-mapped IPv6 addresses; HTTPS loopback literals are rejected. Literal loopback HTTP remains supported and explicitly allowlisted private HTTPS endpoints remain supported.
- Added regression tests for special-use literals, HTTPS loopback rejection, local HTTP compatibility and private HTTPS compatibility.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `b96436f8977a30f8ef7ded46b42a00d621d68989`; tests `06de57b5db4401e1fa332586e38fbce58f7fd16e`; matrix `f399a35ba453afa1b13aa6747cdae909a035cf4d`.
- Verification: GitHub writes succeeded; runtime tests, lint, type checks, package install, DNS-rebinding tests and live MCP interoperability were not executed. No test pass count is claimed.
- Public review: the official MCP 2026-07-28 Streamable HTTP spec requires POST request messages and Origin validation by servers; its security guidance calls out DNS rebinding and redirects. The official Python SDK documentation now describes a v2 line using httpx2 and a changed custom-client API, while this repository pins SDK v1.30.0. Avoid mixing v1 and v2 client APIs without a planned migration and contract tests.
- Remaining risk: hostname DNS resolution is not pinned at connection time. Exact host allowlisting and literal-IP rejection do not fully prevent DNS rebinding. Redirect and egress controls also need end-to-end verification.
- Benchmark impact: no coding benchmark or Linux kernel benchmark executed; no model quality, latency, token or cost claim.
- Next milestone: implement and test a connection-time DNS-pinning transport compatible with the pinned SDK v1, or plan a separately reviewed SDK v2 migration with custom httpx2 transport injection; verify TLS SNI/Host preservation, redirect rejection, cancellation and DNS rebinding under a controlled test resolver.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (provider diagnostic classification)

- Re-inspected the existing diagnostic schema and tests before editing. The classifier previously concatenated stage and error code, then checked the generic word `model` as a model-reasoning signal. Consequently, a protocol defect emitted from a `model_gateway` stage (for example a missing tool-call ID) could be misclassified as model reasoning rather than provider protocol.
- Updated `agent_platform/diagnostics.py` to classify explicit stable error identifiers before stage-name fallbacks. Added protocol identifiers for missing/mismatched tool-call IDs, invalid stream deltas, invalid finish reasons, response-shape errors, stream assembly errors and provider error mapping; added specific context, tool-schema, retrieval, state, execution, validation and model-refusal identifiers.
- Added regression tests proving provider protocol, tool-schema and context failures from a generic model-gateway stage retain the correct category.
- Changed paths: `agent-platform/agent_platform/diagnostics.py`, `agent-platform/tests/test_diagnostics.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: diagnostic classifier `74286ab439051c61faea7bf373b0a36756ae8aef`; regression tests `db4c477ad80d3e8821572466ec34a9374ed30592`; matrix/status updates follow.
- Verification: GitHub source and test updates succeeded. pytest, Ruff and mypy were not run because this session has no local repository execution environment. No automated test pass count is claimed.
- Benchmark impact: this reduces a known category-confusion risk in future provider evaluations. No model benchmark was executed; no pass-rate, latency, token or cost improvement is claimed.
- Remaining risks: traces are not yet emitted from model/MCP execution boundaries; current redaction and taxonomy are schema utilities, not a durable tracing pipeline. SDK-v1 DNS hostname pinning remains outstanding.
- Next: wire diagnostic events into provider normalization and MCP dispatch; add contract fixtures for tool-call IDs, multiple calls, malformed arguments, finish reasons, streaming assembly and tool-result association. Then execute the test suite in a local runtime.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (MCP redirect regression coverage)

- Inspected the latest stateless MCP HTTP client and its existing transport tests before adding coverage.
- Added `agent-platform/tests/test_mcp_redirect_policy.py` with mocked 301, 302, 303, 307 and 308 responses. Tests assert the client does not follow a redirect, forward configured credentials to the redirected origin, or replay the JSON-RPC body on a 307.
- Design choice: keep redirects disabled rather than allowlist redirect destinations or attempt same-origin redirect following in the application layer. This is the narrowest credential-safe behavior for configured MCP endpoints; operators should configure the final canonical endpoint directly.
- Changed paths: `agent-platform/tests/test_mcp_redirect_policy.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Test execution: not run; this session had GitHub repository access but no local Python runtime. No pass count is claimed.
- Remaining risks: hostname DNS resolution/pinning and actual socket-level egress enforcement remain outstanding. MockTransport tests establish redirect policy only; they do not prove DNS rebinding resistance or live TLS behavior.
- Alternatives considered: follow same-origin redirects (less strict and introduces origin canonicalization edge cases); follow only explicitly allowlisted redirect hosts (still permits credential/body forwarding to a second trust domain); reject all redirects (selected).
- Benchmark impact: no model or coding benchmark run. This adds security regression coverage without claiming a runtime security improvement.
- Next: implement a DNS-pinned connection backend or adopt a separately tested SDK transport hook; then run the full quality gate in a real checkout.
- No hosted CI added; no curriculum/prototype changes; no production-readiness claim.


## Quality-gate record — 2026-12-19 (MCP SSE total-stream budget)

- Re-inspected the stateless MCP transport, existing SSE tests, provider capability profile and latest implementation matrix. Individual SSE data events were bounded, but total stream bytes were not. An endpoint could therefore keep a request alive with unbounded keepalive comments, empty events or unrelated notifications until the request deadline.
- The stateless transport now applies the configured response-byte budget to the complete SSE stream as well as individual event data. The existing hard request deadline remains the independent time bound.
- Added regression tests for comment/keepalive floods and unrelated notification floods. Both must fail closed once the total stream budget is exceeded.
- Alternatives considered: rely on timeout only (rejected: permits excess bandwidth/CPU during the timeout window); bound data events only (existing gap: comments and unrelated events bypass); bound all received SSE line bytes plus retain the deadline (selected). The parser still uses HTTPX line iteration, so a single enormous line may be allocated by the HTTP stack before the post-yield byte check; lower-level chunk framing remains a future hardening item.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/STATUS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- GitHub source/test writes succeeded. Runtime pytest, Ruff, mypy and live MCP interoperability were not executed in this session; no test pass count is claimed.
- Benchmark impact: no coding or Linux kernel benchmark executed. This improves bounded-resource behavior of the MCP HTTP transport; no model quality, task success, latency or token savings are claimed.
- Next: enforce a pre-allocation SSE line/chunk budget and connection-time DNS resolution pinning, then wire provider contract tests into an executable coding workflow.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (pre-allocation SSE line bound)

- Re-inspected the current stateless HTTP transport and its SSE regression suite. The prior aggregate stream limit was checked only after HTTPX line iteration yielded a complete line, so a peer could force the line decoder to buffer an oversized unterminated line before application code enforced its budget.
- Replaced line iteration with incremental decoded-byte chunk parsing via aiter_bytes(). The parser checks aggregate response bytes before extending its own buffer, caps each line before UTF-8 decoding, preserves CRLF handling, supports multiple data fields, and retains event-size and request-deadline limits.
- Added a regression test that sends an oversized unterminated SSE comment in one chunk and asserts rejection at the stream budget.
- Alternatives: retain line iteration with post-yield checks (rejected: allocation occurs first); parse raw chunks (rejected because it bypasses content decoding and breaks valid content-encoded SSE); parse decoded chunks incrementally (selected).
- Changed paths: agent-platform/agent_platform/mcp/stateless_http.py, agent-platform/tests/test_mcp_stateless_http.py.
- Commits: transport 9379ff01d21553ed9c45fbc0d3144144c811ead9; decoded-chunk adjustment f605439b6d6b1e2e20df87b15e9610e425b74eb5; regression test 4bf82090b8b40ba5b268d533d1f4cedcf21dccce.
- Verification: GitHub writes succeeded. pytest, Ruff, mypy and live MCP interoperability were not run; this session has no local checkout/runtime. No test pass count is claimed.
- Limitation: the HTTP stack still allocates each yielded network/decompression chunk before application code sees it. The parser prevents unbounded line accumulation and caps the application buffer; transport-level chunk and decompression budgets remain a residual risk.
- DNS hostname resolution/pinning, TLS SNI/Host preservation and socket-level egress enforcement remain outstanding.
- Benchmark impact: no general coding or Linux kernel benchmark run. No accuracy, latency, token or cost improvement is claimed.
- Next: implement an HTTPX-compatible connection-time DNS pinning transport with a controlled resolver test, then execute the complete MCP security suite and provider protocol contract tests.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-19 (bounded provider streaming tool-call assembly)

- Re-inspected the current repository tree, previous session records, provider normalizer, capability profile, diagnostic trace schema, and existing provider contract tests before editing. The non-streaming contract already rejected malformed tool arguments and associated results by exact call ID, but there was no reusable bounded assembler for fragmented Chat Completions stream deltas.
- Added `assemble_chat_completion_stream` in `agent_platform/provider_contracts.py`. It accepts already-decoded JSON chunks, assembles content and multiple tool calls by stable numeric indices, enforces chunk/content/per-call argument budgets, rejects malformed roles/indices, changed IDs, incomplete calls, truncated JSON and post-finish data, then routes the assembled response through the existing strict normalizer.
- Added regression tests for fragmented multi-tool-call assembly, out-of-order indices, content accumulation, malformed/incomplete sequences, changed IDs, truncated arguments and resource budgets. Corrected the test expectation for invalid configuration (ValueError rather than protocol error) after inspecting the committed test source.
- Alternatives: parse SSE in the provider contract module (rejected: framing belongs to transport); append deltas without size bounds (rejected: unbounded accumulation); assemble bounded decoded chunks then reuse strict normalizer (selected). The assembler is not an SSE parser and does not execute tools.
- Changed paths: `agent-platform/agent_platform/provider_contracts.py`, `agent-platform/tests/test_provider_contracts.py`, `agent-platform/docs/PROVIDER_CONTRACTS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`, `agent-platform/SESSION-31.md`.
- Commits: assembler `eb8a11c509619df4f832400c15cc5e3debf875d5`; tests `5e2b057cace1b1f0671cd60a277a4fe4e9d3b4b6`; test correction `6ca7de23e8973b53afa72dbd815d75fbe6a8274c`; docs `20299a635152cb12a573b627e6e738d5e918e110`; matrix `c07449259b42cfcbe7fe85420ed7664654b71a1c`.
- Verification: GitHub source/test/doc/matrix writes succeeded. No local checkout or Python runtime was available through the connected repository tool, so pytest, Ruff, mypy, package install, smoke tests and live provider calls were NOT run. No automated pass count is claimed.
- Benchmark impact: no benchmark executed. This adds a deterministic provider contract primitive and negative test cases; it does not claim a model quality, task-success, token or latency improvement.
- Remaining risks: no SSE parser/provider transport integration, no Responses API assembler, no provider active capability probe, no DNS-pinned HTTP backend, and no runnable coding workflow. The HTTP layer still controls framing and its own byte/time limits. A hostile chunk can still consume memory up to the configured assembler budget; upstream JSON decoding has its own allocation cost.
- Next: wire the assembler into a mock Chat Completions provider adapter and test continuation after tool results, then run all tests in a real checkout. Continue the DNS-pinned MCP transport as a separate security milestone. Do not start the web UI until the model/tool execution vertical slice has an executable path.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-19 (fixed Linux kernel/driver benchmark v1)

- Inspected the latest `agent-platform/` implementation matrix, provider contract tests, status history and repository structure. The prior milestone required a reproducible Linux kernel benchmark but no fixed task set or pinned source baseline existed.
- Added a versioned ten-task benchmark manifest under `agent-platform/benchmarks/linux-kernel-driver-v1/`. Tasks cover probe/remove lifecycle, call-graph navigation, resource cleanup, locking/concurrency, interrupt handling, DMA API correctness, error paths, independent patch review, KUnit test generation and build/debug diagnosis.
- Each task defines objective acceptance criteria and evidence artifacts. The manifest defines weighted scoring, metadata capture, repeat-run guidance, failure categories and isolation rules. No gold answers or model scores were fabricated.
- Pinned the upstream stable source to Linux `v6.18.68`, commit `a3c82e3f4eda6662daba4bc5b67b4078cc76aa60` (2026-12-14). A new source snapshot must become a new benchmark version rather than silently mutating v1.
- Alternatives: floating linux-stable (rejected because the baseline drifts); mainline HEAD (rejected for this first stable reproducibility track); pinned stable release commit (selected).
- Changed paths: `agent-platform/benchmarks/linux-kernel-driver-v1/tasks.json`, `agent-platform/benchmarks/linux-kernel-driver-v1/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: manifest `de6673b36a6cb6d8a144325e71d9f703f48b1e52`; README `bb3648fd6d87e97c04359e02d45c1dace22cad95`; matrix and status updates follow.
- Verification: GitHub create-file operations succeeded. No local checkout, JSON schema validation, pytest, lint, kernel build or benchmark task execution was available in this session. No automated pass count or benchmark baseline is claimed.
- Benchmark impact: establishes the first fixed Linux-specific task set and scoring criteria. There are no model/harness comparisons or success-rate measurements yet.
- Public MCP review: the official MCP specification revision `2026-07-28` is now stateless for Streamable HTTP, removes protocol sessions and standalone GET streams, and requires per-request metadata/routing headers. The official Python SDK security advisory published 2026-10-02 documents cross-origin redirect credential/body forwarding in affected versions; fixed versions are Python SDK `1.30.0` and `2.2.0`. The repository pins `mcp==1.30.0`, so retain the redirect regression coverage and do not downgrade. Sources: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx ; https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-5h93-6whr-6q8j
- Remaining risks: DNS hostname resolution/pinning is still outstanding in the SDK-v1 transport; benchmark task gold fixtures and runner are not yet implemented; no local quality gate was run.
- Next milestone: add the general 10-task benchmark and a deterministic evaluator/metadata validator, then execute the provider mock adapter contract suite in a local checkout. Continue DNS-pinned MCP transport as the highest-priority security remediation.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## MCP transport header ownership — 2026-12-19

- Re-inspected the 2026-07-28 stateless Streamable HTTP adapter and its endpoint-policy tests. Configured headers were validated for CR/LF injection but could still supply transport-owned fields such as Host, Content-Length, Accept, Content-Type and MCP routing headers. Duplicate names differing only by case were also accepted.
- The adapter now rejects invalid header-name tokens, case-insensitive duplicate names, hop-by-hop/framing headers, standard request headers generated by the client, and all configured `MCP-*` headers. Authentication and ordinary application headers remain supported.
- Added negative tests for ten reserved headers, case-insensitive duplicates, and a positive test for Authorization plus a tenant header.
- Alternatives: trust HTTPX header merging (rejected: ambiguity and potential framing/routing conflicts); silently strip conflicting headers (rejected: hides misconfiguration); reject conflicts at configuration validation (selected, fail-closed).
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/STATUS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Verification: source and tests committed through GitHub; no local Python runtime was available in this run, so pytest/Ruff/mypy were not executed and no automated pass count is claimed.
- Benchmark impact: no benchmark executed. This reduces transport header-confusion risk; no model quality or task-throughput gain is claimed.
- Remaining risks: DNS hostname resolution is not pinned to an approved address; transport-level egress policy remains outstanding. A trusted resolver/pinned transport is the next security milestone.
- Current protocol reference: the official 2026-07-28 Streamable HTTP specification requires per-request POST, both JSON and SSE Accept types, and request-scoped JSON/SSE responses; this change reserves the headers the transport itself owns. https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-20 (fixed benchmark manifests)

- Re-inspected the current provider contracts, diagnostic schema, implementation matrix and recent status history. The matrix referenced a kernel benchmark pin, but there was no standalone discoverable benchmark manifest under `agent-platform/evals/`; the general coding suite was also not represented as a versioned set of task acceptance criteria.
- Added `agent-platform/evals/benchmark-v1.json` with ten general coding tasks and ten Linux kernel/driver tasks. The kernel suite pins upstream `torvalds/linux` commit `10d1066aa67c856816581a4c474dc57db092078e`, dated 2026-12-17. Each task has explicit acceptance criteria and likely diagnostic failure classes. The score weights functional correctness and regression-free validation most heavily (60%), then security/concurrency (15%), maintainability/review (10%), repository understanding (10%) and tool/context efficiency (5%).
- Alternatives considered: keep task descriptions only in prose (rejected: difficult to execute consistently); store tasks in an unversioned spreadsheet (rejected: poor diffability and weak schema); use a versioned machine-readable manifest (selected: reviewable, portable and suitable for a future runner). Model-only and agent-harness comparisons are explicitly separated.
- Changed paths: `agent-platform/evals/benchmark-v1.json`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: benchmark manifest `805b182031f1e9fe23b75f9118415401a392c7be`; implementation matrix update follows; status update follows.
- Verification: inspected the latest GitHub repository state and fetched the newly created manifest after commit. JSON parsing and benchmark execution were not run because no local checkout/runtime is exposed by the repository connector. No test pass count or baseline score is claimed.
- Benchmark impact: establishes repeatable task definitions and objective acceptance checks; no model ranking, Cursor parity, accuracy, latency, token or cost claim is made. The Linux benchmark base is a public upstream commit, not a private kernel repository.
- Remaining risks: no executable runner, synthetic general fixture commit, task-specific hidden tests, or repeat-run aggregation yet. Some kernel tasks require selecting precise target subsystems and producing licensed/synthetic seeded defects before execution. The existing kernel benchmark entry in the matrix is retained; this manifest is a new explicit v1 task catalog pinned to a separate upstream snapshot.
- Next milestone: implement the benchmark runner schema validator and campaign metadata capture, then create the synthetic general fixture and run one baseline with a locally configured model. Continue MCP DNS pinning as a separate security blocker; no transport pinning is claimed here.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-20 (deterministic mock provider continuation)

- Re-inspected the latest repository status, provider normalization/stream assembly contracts, diagnostics and implementation matrix. The prior milestone called for a mock provider adapter that exercises exact tool-call ID association and continuation after tool results; strict normalization helpers existed but no end-to-end scripted loop.
- Added `agent_platform.mock_provider.MockChatCompletionProvider`, a deterministic, no-network adapter that replays scripted Chat Completions responses, normalizes assistant turns before dispatch, invokes the supplied executor sequentially, associates results by exact call ID, and continues until a final assistant response. It rejects duplicate call IDs, malformed executor outputs, script exhaustion and round/tool-call budget overflow before dispatch.
- Added focused async tests for two-call continuation, exact result IDs, fail-closed call-count limits, duplicate IDs, incomplete scripts and malformed executor outputs. The executor callback must be the production authorization/grant/schema/approval/audit gate; the mock adapter itself is not a security boundary and performs no external side effects.
- Alternatives: live provider requiring credentials (rejected: nondeterministic/offline-unfriendly); normalization-only tests (rejected: miss continuation); scripted loop around existing contracts (selected: reproducible and exercises orchestration seam).
- Changed paths: `agent-platform/agent_platform/mock_provider.py`, `agent-platform/tests/test_mock_provider.py`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `de9b488299b0a5f9c67a79d7b548cc106a982028`; tests `67d8cf8de717c3b11bf5088c9dcbc08324d72b40`; test cleanup `9001d9aa100961fa5564e3061844d17a8f442512`; README `a58dc991284b027e8c422224b347b2f7f8116b98`; matrix `6feeda88a38c45adb858138d0e30d108ed051cbc`.
- Verification: GitHub writes and subsequent reads succeeded. Local pytest, Ruff, mypy, package install and provider integration smoke tests were not executed because the repository connector does not expose a local checkout/runtime. No automated pass count is claimed.
- Benchmark impact: adds deterministic continuation behavior for future provider evaluation. No model benchmark, task-success rate, latency, token or cost result is claimed.
- Remaining risks: this is a scripted Chat Completions contract adapter, not a production model gateway; it does not parse SSE framing, Responses API events, token usage or provider errors. The callback must be wired to the shared invocation gate. SDK-v1 MCP DNS hostname pinning remains unresolved.
- Public protocol review: MCP specification `2026-07-28` describes stateless Streamable HTTP discovery and per-request metadata; official TypeScript SDK docs recommend Streamable HTTP for remote servers and stdio for local subprocesses. OpenAI's function-calling guide describes the application-owned multi-step tool loop and call-ID association. Sources: https://modelcontextprotocol.io/specification/2026-07-28/basic ; https://ts.sdk.modelcontextprotocol.io/server ; https://developers.openai.com/api/docs/guides/function-calling.
- Next milestone: add malformed/truncated streaming and tool-result continuation fixtures, wire diagnostics into provider execution, and continue DNS-pinned MCP transport remediation. Run the local quality gate when a checkout/runtime is available.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.



## Quality-gate record — 2026-12-20 (bounded capability probe orchestration)

- Inspected the latest provider contracts, capability profile, benchmark manifests, MCP transport and prior session record. Capability profiles existed, but there was no reusable bounded coordinator for adapter-supplied probes.
- Added `CapabilityProbeRunner` with per-feature deadlines, bounded concurrency, tri-state evidence, exception-message suppression and cancellation propagation. Added async regression tests for supported/unsupported/unknown, timeout isolation, cancellation and invalid return values.
- Alternatives: infer support from provider labels (rejected); one monolithic probe (rejected); independent bounded feature probes (selected).
- Changed paths: `agent-platform/agent_platform/capability_probe.py`, `agent-platform/tests/test_capability_probe.py`, `agent-platform/docs/CAPABILITY_PROBES.md`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`, `agent-platform/SESSION-32.md`.
- Commits: `2a5bc6e87d0322147ea0334a3ceea8f36979251c` (implementation), `ee6f2434dae9d1228dcff746ccb040fb48c0b36c` (tests), `ba6487dbb910c6db3db3369b170264985d9c90c1` (probe docs); status/readme/matrix/session records follow.
- Verification: GitHub writes/read-back only. Local tests, lint, type checks, package install and live provider probes were not run. No test pass count or provider compatibility claim is made.
- Benchmark impact: supplies a consistent capability evidence collector; no benchmark execution or provider ranking is claimed.
- Remaining risks: provider-specific adapters and active probes remain unwired; DNS-pinned MCP transport, complete server lifecycle and runnable product/UI remain incomplete.
- Next milestone: wire a provider-specific local probe adapter and streaming contract through secure tool dispatch; continue remote MCP DNS pinning.
- No hosted CI; curriculum and prototype directory untouched; no production-readiness claim.


## Quality-gate record — 2026-12-20 (local Ollama provider vertical slice)

- Inspected the latest repository state, provider normalization contracts, capability profiles, package dependencies, README, matrix and previous status entry. The repo had deterministic mock provider tests and a bounded capability probe coordinator, but no real provider adapter.
- Added `agent_platform.ollama_provider.OllamaChatProvider` for native Ollama `POST /api/chat` with `stream:false`, exact model identifiers, optional tool schemas, strict conversion of Ollama object arguments into the provider-neutral Chat Completions contract, and sanitized HTTP/timeout failures.
- Security policy: this adapter accepts only plain HTTP to a literal loopback IP. It rejects DNS hostnames, non-loopback addresses, HTTPS, URL credentials, query strings and fragments. This deliberately avoids silently allowing cloud egress from the local provider. Remote providers require separate explicit adapters and disclosure. The adapter never executes tool calls; the caller must route normalized calls through the existing schema/grant/approval/audit gate.
- Added MockTransport tests for endpoint policy, exact model ID/request mode, tool-call argument normalization, malformed tool arguments and secret-safe HTTP errors.
- Alternatives considered: reuse OpenAI-compatible `/v1/chat/completions` (rejected for the first adapter because native Ollama's tool argument shape and API behavior differ); add a generic remote OpenAI-compatible adapter (rejected because it expands egress policy and compatibility assumptions); native local Ollama adapter with strict loopback policy (selected).
- Changed paths: `agent-platform/agent_platform/ollama_provider.py`, `agent-platform/tests/test_ollama_provider.py`, `agent-platform/docs/OLLAMA_PROVIDER.md`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: `802b4b887e28686bf9bb83cc9f7687a45b47bc3d` (adapter), `1e24a1b9edf7e3372f51f11498d07f10d43cf1ef` (tests), `f5ba6a3fe993d6be4ffe38d08e807c6847690c3d` (provider notes); README/matrix/status updates follow.
- Verification: GitHub file writes and source read-back are available. No local checkout or Python execution runtime is exposed by this connector, so pytest, Ruff, mypy, package install and live Ollama smoke tests were not run. No automated pass count or actual provider capability claim is made.
- Benchmark impact: enables future real local-provider evaluation while preserving the same normalization boundary; no benchmark campaign or quality/latency/token improvement is claimed.
- Remaining risks: streaming and streaming tool deltas are not wired; capability probes remain adapter-supplied and have not been executed against a model; the adapter is not yet connected to a task engine or UI. The MCP SDK-v1 DNS hostname resolution/pinning and egress policy remain high-priority security work.
- Next milestone: add bounded Ollama streaming chunk assembly and cancellation tests, then connect normalized calls to the shared invocation gate without bypassing approval checks. Preserve local-only behavior and do not claim live compatibility until a user-run smoke test passes.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-20 (MCP catalog fingerprint completeness)

- Re-inspected the SDK v2 discovery probe, current implementation matrix and latest MCP upstream release/security notes. The existing digest covered only tool name and input schema. It would not invalidate cached tool metadata after a description, output schema or annotation/permission-hint change.
- Expanded deterministic fingerprint input to include description, input schema, output schema and annotations. Added JSON/Pydantic normalization; unknown object representations are never serialized, avoiding unstable addresses or accidental secret-bearing repr strings.
- Added focused tests for order independence, description/output-schema/annotation invalidation and opaque-object redaction behavior.
- Alternatives: hash only input schemas (rejected: misses changed model instructions/output contract/permission hints); hash repr() of SDK objects (rejected: unstable and may leak); hash normalized contract fields (selected).
- Changed paths: `agent-platform/experiments/mcp-sdk-v2/probe.py`, `agent-platform/experiments/mcp-sdk-v2/tests/test_probe.py`, `agent-platform/experiments/mcp-sdk-v2/docs/CATALOG_FINGERPRINT.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Verification: GitHub file writes and read-back only. pytest, uv lock/sync, Ruff and mypy were not run because no local checkout/runtime is exposed. No automated pass count is claimed.
- Benchmark impact: prevents a cache key from remaining stable when model-visible descriptions, output schemas or read-only hints change. No benchmark campaign or token/correctness gain measured.
- Remaining risks: this remains an isolated SDK v2 discovery experiment, not production cache invalidation or permission enforcement. Unknown SDK object types collapse to type identity; if an SDK adds a semantically relevant non-JSON field, the adapter must explicitly normalize it. No GitHub MCP credentials/server are configured by this change.
- Current upstream check (2026-12-20): official Python SDK v2 docs identify v2 as the stable line implementing MCP 2026-07-28 and support stdio, Streamable HTTP and SSE; official servers v2.9.0 release (2026-12-18) fixes filesystem server through 2.4.3 and Git server through 2026.12.11. New deployments should use filesystem 2.5.0 and Git 2026.12.18. Sources: https://py.sdk.modelcontextprotocol.io/v2/ ; https://github.com/modelcontextprotocol/servers/releases.
- Next: execute the focused probe tests and generate uv.lock in a real checkout; then add mock SDK v2 server negotiation tests before considering production dual-stack routing.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.



## Quality-gate record — 2026-12-20 (MCP input/output schema validation)

- Re-inspected the current repository, latest SDK v2 probe, test fixture and implementation matrix. The probe validated input JSON Schemas but did not validate advertised output schemas.
- Extracted a reusable catalog validation helper and extended validation to output schemas when present. Invalid metadata reports only tool name, schema direction and exception class; schema bodies and exception text are not reflected.
- Added four regression tests: both schemas valid, malformed output schema, malformed input schema, and absent output schema compatibility. Together with the existing five fingerprint tests, nine test cases are authored in this isolated probe suite.
- Alternatives: input-only validation (rejected); reflecting validator messages (rejected due to attacker-controlled schema data); direction-tagged, redacted validation results (selected).
- Changed paths: agent-platform/experiments/mcp-sdk-v2/probe.py, agent-platform/experiments/mcp-sdk-v2/tests/test_probe.py, agent-platform/experiments/mcp-sdk-v2/README.md, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/SESSION-37.md, agent-platform/STATUS.md.
- Commits: 3defe139a1caf289e7bce67fc4a29e6ee8e0f3e9; 15e53375f9b633282e249f44aca99cc7be8a8a65; dbb09af12dc64902a807549bdc72f09e85fb1824; f0f33a91f995c02210abc6fb967e850f5048731c; e67817190c6baef699e06261f54c15a9246505ea; c4309913411366ad616d3f108beeb74f71b9248f.
- Verification: GitHub writes succeeded. Local pytest, Ruff, mypy, uv lock/sync and live MCP fixture tests were not run because no local checkout/runtime is exposed. No automated pass count is claimed.
- Benchmark impact: improves validation coverage for discovered tool contracts; no coding benchmark or token/cost/latency improvement measured.
- Remaining risks: SDK v2 remains an isolated read-only experiment. The transitive lockfile, mock-server protocol negotiation, production grant/approval/audit integration and DNS-safe remote egress still need implementation and runtime verification. No GitHub MCP credentials/server are configured.
- Next milestone: execute this isolated test suite and generate uv.lock in a real checkout, then add local mock-server protocol negotiation, timeout and reconnect tests.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-21 (Responses API stream assembly)

- Re-inspected the provider normalizers, existing Chat Completions stream assembler, provider tests, compatibility notes and status matrix. Completed Responses API payload normalization existed, but there was no decoded Responses SSE event contract, leaving a gap between streaming events and safe dispatch.
- Added `assemble_responses_stream`: bounded decoded event processing, required terminal `response.completed`, authoritative completed-envelope normalization, and exact delta-to-final-output consistency checks for text and function arguments. Failed/incomplete/unknown/post-terminal events are rejected. No tool execution is performed.
- Added incremental argument-size accounting to avoid repeated full-fragment summation on every delta (which would become quadratic for highly fragmented malicious input).
- Added regression tests for text and multiple function-call deltas, mismatched/missing deltas, failed/unknown/post-terminal events, and event/argument limits.
- Alternatives: dispatch from `function_call_arguments.done` alone (rejected: it can precede terminal completion and does not validate the complete response); trust only the final envelope (rejected: drops stream integrity checks); require a completed envelope and cross-check bounded deltas before normalization (selected).
- Changed paths: `agent-platform/agent_platform/provider_contracts.py`, `agent-platform/tests/test_provider_contracts.py`, `agent-platform/docs/PROVIDER_CONTRACTS.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: stream assembler `c9aa0ac80ea20a0728e55dc54315fa261babd74c`; linear argument accounting `b8f70828b6031c458984b2518dc68020fa213826`; tests `95e92305d02bfe67100205c836e747c0cfea46e7`; test correction `982d3f7874c8f8de71d3d059acb4e5c3d722c32d`; documentation, matrix and status updates follow.
- Verification: GitHub updates and subsequent read-back only. No local checkout/runtime is exposed through the repository connector; pytest, Ruff, mypy, package installation and live SSE transport tests were not run. No pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed. This adds a fail-closed streaming protocol contract; no model-quality, latency, token-cost or task-success improvement is claimed.
- Remaining risks: the function accepts decoded event objects, not raw SSE bytes; transport-level framing, UTF-8, event-size, timeouts and cancellation remain to be verified. Provider-specific event variants may require adapters. Delta cross-checking expects complete delta coverage for every final text/function argument item and should be validated against real SDK/provider fixtures.
- Next milestone: run the provider contract tests in a real checkout, add official-provider fixture captures with secrets removed, then wire the stream contract into a provider transport and add an optional user-run capability probe. Keep MCP approval and DNS-safe egress remediation ahead of broad integrations.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-21 (diagnostic strict-JSON hardening)

- Re-inspected diagnostic serialization and tests. redact() preserved Python NaN and infinities as floats; Python's default JSON encoder emits non-standard NaN/Infinity, while strict JSON consumers reject them. This undermines the promise that diagnostic traces are portable JSON.
- Updated redaction to preserve finite floats but replace non-finite floats with [non-finite-number], including nested metadata.
- Added a regression test that serializes all three non-finite values with json.dumps(..., allow_nan=False) and verifies finite values remain numeric.
- Alternatives: reject the whole trace (would lose useful diagnostic context); stringify every float (would change valid telemetry types); replace only non-finite floats with a stable marker (selected).
- Changed paths: agent-platform/agent_platform/diagnostics.py, agent-platform/tests/test_diagnostics.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Verification: GitHub updates and read-back only. pytest, Ruff and mypy were not executed in this connector-only environment; no test pass count is claimed.
- Benchmark impact: no benchmark executed; no task-success, token, latency or cost improvement claimed.
- Remaining risks: diagnostic field-size limits and redaction pattern coverage still require adversarial tests; trace records are metadata-only by design.
- Next milestone: connect provider stream contract to a mock provider and approval-gated tool dispatcher, then run the local quality gate.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-21 (mock tool executor deadlines and cancellation)

- Re-inspected the latest provider stream assembler, mock provider loop, tests and implementation matrix. The deterministic mock tool loop had bounded rounds and call counts, but an executor could hang indefinitely and there was no explicit cancellation regression test.
- Added a configurable per-tool executor deadline to MockChatCompletionProvider (default 30 seconds; accepted range greater than zero through 300 seconds). A timeout stops the scripted run with a sanitized ProviderProtocolError; caller cancellation propagates and cancels the in-flight executor.
- Added regression coverage for timeout, cancellation propagation/cleanup, and invalid timeout values including booleans and non-finite floats.
- Alternatives: no timeout (rejected: a stuck executor can hang the harness); retry after timeout (rejected: the operation's outcome can be ambiguous and replay can duplicate side effects); bounded one-shot execution with cancellation propagation (selected). The mock has no network side effects; production adapters must retain their own idempotency and unknown-outcome policy.
- Changed paths: agent-platform/agent_platform/mock_provider.py, agent-platform/tests/test_mock_provider.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Commits: implementation 9afc530d6baf25aa85752bcf7869e1a19abc3243; tests 9f241e7f3cdbb9518829a4f0e0b29893f7c84e73; matrix commit recorded separately; status update follows.
- Verification: GitHub writes and read-back only. No local checkout/runtime is available through the connected repository interface; pytest, Ruff, mypy and package smoke tests were not run. No automated pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed. The mock harness now has deterministic timeout/cancellation behavior for future orchestration failure tests; no model quality, task-success, latency or token improvement is claimed.
- Remaining risks: this is a mock orchestration harness, not a production task engine. Production provider transports still need raw SSE framing limits, deadlines, cancellation and restart recovery tests. MCP approval-boundary integration and remote DNS-safe egress remain separate blockers.
- Next milestone: connect the real provider transport to the shared schema/grant/approval/audit dispatcher, then execute this test suite in a local Python 3.11+ checkout. Current public references: MCP 2026-07-28 Streamable HTTP uses request-scoped POST JSON/SSE and cancellation by closing the response stream; Ollama streaming requires accumulating tool-call chunks before continuing; OpenAI documents multi-step tool-call execution with bounded deadlines. See official references linked in the session report.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-22 (Ollama capability metadata adapter)

- Re-inspected the latest repository status and provider capability contracts. The shared runner was present, but no concrete local-provider metadata adapter converted Ollama model metadata into the tri-state profile.
- Added a pure profile_from_ollama_show() adapter. It reports tool calling only when the model explicitly advertises the tools capability; missing metadata stays unknown. It accepts one positive integer context-length metadata value and rejects malformed or ambiguous values. It deliberately does not infer streaming, structured outputs, cancellation, token accounting, parallel calls or reasoning controls.
- Alternatives: infer features from the Ollama endpoint existing (rejected: endpoint availability says nothing about model support); probe every feature with prompt-bearing live requests (rejected for this first safe slice: it transmits prompts and can conflate model behavior with protocol support); normalize explicit model metadata and leave untested features unknown (selected).
- Changed paths: agent-platform/agent_platform/ollama_capability_probe.py, agent-platform/tests/test_ollama_capability_probe.py, agent-platform/docs/OLLAMA_CAPABILITY_PROBES.md, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Commits: adapter 62956d2a5be261043f7b11abe31538c8a7e776b1; tests 08e30315c693e743981b57d3a6ffda4c13c1dace; docs d13743d8b2bfb0a54bab896645a9f12673e196af; matrix 723cc36d620ac7674822ff0979c039bf0305aff7; status update follows.
- Verification: GitHub source writes succeeded. This connected repository interface does not expose a Python checkout/runtime, so pytest, Ruff, mypy, package installation and live Ollama probing were not run. No pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no model quality, token, latency or task-success improvement is claimed. The change provides a deterministic metadata normalization primitive for future fair model comparisons.
- Remaining risks: model metadata is not proof of end-to-end tool-loop correctness; exact-model contract tests remain required. No local Ollama endpoint was contacted, and local-only network isolation has not been verified by this change.
- Next milestone: connect this adapter to a user-configurable Ollama model profile, add mock /api/show transport tests, and execute the accumulated provider/MCP regression suite in a local Python 3.11+ checkout. Continue approval-boundary integration and current MCP protocol migration.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-22 (bounded local Ollama metadata discovery)

- Re-inspected the current branch status, Ollama metadata adapter, capability runner, provider capability schema and tests. The previous slice only normalized a caller-supplied `/api/show` object; there was no safe network adapter to obtain it.
- Added `fetch_ollama_capability_profile()`: POSTs the exact model ID to native `/api/show` through a literal loopback IP only, disables environment proxy inheritance and redirects, bounds request timeout to 15 seconds, caps decoded response bytes at 256 KiB, and rejects malformed JSON/non-success responses without exposing request headers or endpoint details.
- Extended metadata normalization to read Ollama's optional `thinking.values` as evidence for reasoning controls. It does not infer tool-loop interoperability, streaming, structured output, cancellation, parallel calls or token accounting.
- Added HTTP contract tests for exact request payload, model metadata, endpoint rejection (DNS names, non-loopback IP, HTTPS, credentials, query/fragment/path), redirect rejection, malformed JSON, response size and unsafe timeout inputs including a huge integer.
- Alternatives: (1) accept arbitrary endpoint URLs (rejected: SSRF and local-only guarantee violation); (2) use hostname allowlisting and ambient proxy configuration (rejected: DNS rebinding/proxy escape risk); (3) require literal loopback IP, disable proxy/redirects and cap response resources (selected). This intentionally does not support remote inference; remote models must use a separately configured, explicitly disclosed provider path.
- Changed paths: `agent-platform/agent_platform/ollama_capability_probe.py`, `agent-platform/tests/test_ollama_capability_probe.py`, `agent-platform/docs/OLLAMA_CAPABILITY_PROBES.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `b3ca0c129bef09ae20704400f2a81ebf26a11093`; HTTP tests `67cbd96741b42b0ea94ffbef1492c8beb748e80b`; timeout edge-case hardening `0afe04557110b47c5ed9af929488f6ce617a1349`; huge-integer regression `7a26e8bc6850494a28fd9b6484d0c7ef6658c110`; docs `60047f51840518b9ea0d8a4dbb3ac1105645e6d1`; matrix `29fc25325b14bb83668861ffbc6581bd311eb8cd`. This status update is committed separately.
- Verification: GitHub file writes/read-backs only. No local checkout, Python runtime, pytest, Ruff, mypy, dependency audit or live Ollama service was available through this run's repository connector. No tests are claimed as passed.
- Public compatibility check: Ollama's current `/api/show` documentation describes model capabilities metadata, including tool calling and thinking controls; MCP's 2026-07-28 Streamable HTTP revision removes protocol sessions and requires per-request metadata, while the platform's production SDK-v1 adapter remains separate from the experimental stateless adapter. References: https://docs.ollama.com/api/show ; https://modelcontextprotocol.org/specification/2026-07-28/basic/transports/streamable-http ; https://modelcontextprotocol.org/specification/2026-07-28/changelog.
- Benchmark impact: no model benchmark or coding task campaign executed; no task-success, latency, token or cost improvement is claimed.
- Remaining risks: HTTP helper is loopback-only by design and does not currently prove actual model tool calling; tests are authored but unexecuted; no local model configuration UI integration; no live Ollama test. MCP approval inbox, full current-spec integration, official GitHub MCP connection and app UI remain incomplete.
- Next milestone: run the focused Ollama capability suite in a checked-out Python environment, then wire this helper to the model-profile settings with a clear "metadata-only" versus "contract-tested" status. Preserve MCP approval remediation as the top security priority.
- No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.

- Follow-up review caught and fixed IPv6 literal URL formatting; added a dedicated `http://[::1]:11434` mock-transport regression case. Follow-up commits: IPv6 URL fix `7d924af57fc2a54a6f68cf4d7219cbbf8ea1a0f9`; IPv6 test `7c54efea14f6c8195f26b2b7802f245dcf426bd2`; explicit matrix section `fe3562f87fd1f36db8da51323012540e6c7ad9fe`.

## Session 59 — MCP approval expiry input hardening

- Implemented bounded integer TTL (1–86,400 seconds); rejects booleans, fractions, strings and out-of-range values.
- Injected timestamps must be finite numeric values; boolean, string, NaN and infinities fail closed.
- Regression cases added to tests/test_mcp_approval_binding_regressions.py.
- Commits: implementation 9dde4a73d578c656f1d2f32224a13ca319556892; tests c22a258fe4ef212672ee16ce81b8b44410c7ac3b.
- Verification: GitHub write/read-back only; pytest, Ruff, mypy and smoke tests not run. No pass count claimed.
- Benchmark impact: no coding benchmark executed; no performance claim.
- Remaining risks: runtime verification, authenticated approval inbox/UI and full two-server MCP acceptance suite remain outstanding.
- Next: run approval-store and invocation regressions locally, then implement authenticated approval-inbox endpoints with CSRF protection and stale-policy invalidation.
- No hosted CI; curriculum/prototype untouched; not production-ready.


## Session 60 — operator-scoped MCP approval inbox projection

- Added `SQLiteApprovalStore.list_pending(operator_id, now=...)` as a minimal persistence primitive for the next authenticated approval-inbox endpoint. It returns only unexpired pending tickets belonging to the requested operator, ordered by expiry, with server/tool scope and state.
- The projection deliberately excludes raw tool arguments and argument hashes. Ticket IDs are exposed only to the authenticated operator-facing caller and must never enter model context. Blank identities and invalid clocks fail closed.
- Added `tests/test_mcp_approval_inbox.py` for cross-operator isolation, expiry filtering, rejected-ticket filtering, stable ordering/projection shape, and invalid input.
- Alternatives: query all tickets and filter in application code (rejected: risks cross-operator leakage); expose raw arguments for convenience (rejected: may contain private data); query a minimal operator-scoped projection in SQLite (selected).
- Changed paths: `agent-platform/agent_platform/mcp/approval_store.py`, `agent-platform/tests/test_mcp_approval_inbox.py`.
- Commits: implementation `64aa6600262d1bd949e0ce95ec0dc6215440d6d0`; regression tests `3b1196dedfc2c6d902459329dbb8a33cbb1e65e5`.
- Verification: GitHub writes succeeded. Source/test read-back is still required; Python tests, Ruff and mypy cannot run through the repository connector. No pass count is claimed.
- Security review: the inbox projection is operator-scoped at the SQL query boundary; it does not authorize approval by itself. The eventual HTTP endpoint still needs authenticated identity binding, CSRF protection, rate limiting and a separate approve/reject action. Ticket IDs must be kept out of model prompts and logs.
- Benchmark impact: no coding benchmark run; no token, latency or task-success improvement claimed. This creates the persistence seam for the approval UI.
- Remaining risks: there is still no authenticated web approval inbox or API, and no MCP end-to-end acceptance suite. No GitHub MCP server credentials are configured by this change.
- Next: add the authenticated, CSRF-protected operator endpoint around this projection and bind approve/reject actions to the authenticated subject; then execute the full approval/invocation suite in a real Python checkout.
- No hosted CI; curriculum and `workflow-platform/` prototype untouched; not production-ready.


## Session 61 — Stable MCP approval inbox pagination

- Added expiry/ticket keyset pagination to the operator-scoped SQLite approval inbox. Existing SQL filters for operator identity, pending state and expiry remain in force on every page.
- Cursor fields must be supplied together; cursor timestamps must be finite; ticket IDs must be non-empty; page size remains an integer in [1, 500].
- Added a regression for an earlier-expiring approval inserted between page reads, plus malformed-cursor cases. Arguments and argument hashes remain excluded from the projection.
- Changed paths: approval_store.py, test_mcp_approval_inbox.py, docs/MCP_APPROVAL_PAGINATION.md, IMPLEMENTATION-MATRIX.md, SESSION-61.md, STATUS.md.
- Commits: implementation c84c1958c5972910425b9582150c51faa0eda189; tests bb53b16bf9451b8a5f5c7a33bad5844986181082; docs 3329c318abef3bdfd06a3a33f354be187ba9445c; matrix 374bda19f05a6b2c601663e6ad66b05c340b8e4f; session bf65e669ea36cf0c47c46c894c600cd4ef88d6fe.
- Verification: GitHub API writes succeeded; runtime pytest, Ruff, mypy, Docker and MCP integration checks were not available and are not claimed. No pass count.
- Next: authenticated approval inbox API with session-derived operator identity, CSRF-protected decisions, audit trail and stale-policy invalidation.
- No hosted CI; curriculum and workflow-platform prototype unchanged; not production-ready.

- Follow-up regression review corrected the expired-record fixture: creation timestamp 10 (expires 70) is now queried at 120. Commit f2355a613f6174ca03a77fcb3e2aa17ee301697f; recorded in SESSION-61.md. Runtime execution still pending.


## Quality-gate record — 2026-12-22 (approval inbox query-plan index)

- Re-inspected the latest approval store, pagination regression suite, docs and implementation matrix. The inbox now uses bounded keyset pagination, but its repeated operator/state/expiry filters and ordering had no matching composite index; page reads could degrade to table scans as approval history grows.
- Added `idx_approvals_inbox(operator_id, state, expires, id)` during store initialization, after additive legacy-column migrations. This preserves existing databases and matches equality filters followed by the expiry range/order and unique cursor tie-breaker.
- Added an `EXPLAIN QUERY PLAN` regression asserting SQLite selects the named index for the inbox query. Updated pagination documentation and the implementation matrix.
- Alternatives: unindexed scan (rejected: page latency grows with approval history); expiry-only index (rejected: weak selectivity across operators/states); composite operator/state/expiry/id index (selected: matches query predicates and deterministic keyset order). Offset pagination remains rejected because concurrent inserts shift offsets.
- Changed paths: `agent-platform/agent_platform/mcp/approval_store.py`, `agent-platform/tests/test_mcp_approval_inbox.py`, `agent-platform/docs/MCP_APPROVAL_PAGINATION.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: source `f4f6d4e0da8ca84104860ad6eb093c09c8931f50`; query-plan regression `e689ba6fddb60f6fb1bbbd57f1a6135b549f58ab`; docs `e307c605e6be8a3da600983afb8129a35f7d7cd9`; matrix `8576ee702ba7c6e50ff952455ade9ccac7a3b774`; status update committed separately.
- Verification: GitHub writes and read-back are available; no checked-out Python runtime is exposed by the repository connector. Pytest, Ruff, mypy, Docker and live MCP acceptance tests were not executed. The query-plan assertion is authored, not run. No pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no token, task-success, latency or cost improvement is claimed. The index is expected to bound inbox query work better as approval history grows; this hypothesis needs a representative SQLite benchmark.
- Remaining risks: authenticated browser inbox, session-derived operator identity, CSRF-protected decisions, rate limiting, durable audit integration and current-spec MCP transport tests remain incomplete. Ticket IDs must stay operator-only and never enter model context.
- Current public protocol review: the MCP 2026-07-28 Streamable HTTP revision is stateless, uses per-request POST with JSON or request-scoped SSE, removes the old GET stream/session model, and requires protocol metadata plus Origin validation. OAuth guidance requires resource-bound tokens and secure storage. Official server v2.9.0 (2026-12-18) includes filesystem 2.5.0 and git 2026.12.18 fixes; pinning floors is an operator baseline, not proof of runtime safety. Sources: https://modelcontextprotocol.org/specification/2026-07-28/basic/transports/streamable-http ; https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization/security-considerations ; https://github.com/modelcontextprotocol/servers/releases.
- Next: deliver a session-authenticated approval inbox adapter with CSRF verification bound to the web session, then execute SQLite and approval lifecycle tests in a real checkout. Do not expose approval actions without identity and CSRF enforcement.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; not production-ready.


## Quality-gate record — 2026-12-22 (bounded MCP approval argument hashing)

- Re-inspected the latest approval store and inbox regressions. Found that `SQLiteApprovalStore._hash` relied on type hints rather than enforcing its own input contract. Direct callers could pass non-object values, ambiguous nested mapping keys, deeply nested structures or arbitrarily large JSON arguments, consuming memory/CPU before an approval ticket was created.
- Added an independent JSON-object boundary: only JSON primitives/lists/string-keyed objects are accepted; nesting is capped at 64, visited nodes at 20,000, and canonical UTF-8 payload size at 256 KiB. Non-finite numbers and serialization failures are rejected as `ValueError`; hashes remain deterministic and SHA-256 based.
- Added regressions for non-object arguments, integer and Boolean nested keys, NaN, excessive nesting and oversized payloads.
- Alternatives: trust catalog validation alone (rejected: approval persistence is callable independently); silently coerce Python keys/objects (rejected: creates ambiguous hashes); enforce bounded canonical JSON in the store itself (selected).
- Changed paths: `agent-platform/agent_platform/mcp/approval_store.py`, `agent-platform/tests/test_mcp_approval_inbox.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Source commit: `fbdd08e94e321da1ef13e94f3b7e49c64527ce8c`; regression commit: `7d968a67bc35ea564f9dd34f7fbb0cec7bed018c`.
- Verification: GitHub source writes succeeded. Read-back verification is being performed in this run. No local Python runtime/checkout is exposed through the connected repository interface, so pytest, Ruff, mypy, smoke and MCP acceptance tests were not run; no pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark was run; no task-success, token, latency or cost gain is claimed. This reduces denial-of-service and ambiguous-serialization risk at the durable approval boundary.
- Remaining risks: the 256 KiB limit is a store-level cap, not a replacement for JSON Schema validation; authenticated approval HTTP/CSRF wiring, durable audit transactions, production MCP 2026-07-28 transport conformance and end-to-end acceptance tests remain outstanding.
- Next milestone: implement an authenticated approval inbox API with identity bound to the session, CSRF protection and decision audit events; do not expose ticket argument hashes or raw arguments to the browser or model.
- No hosted CI added; curriculum and `workflow-platform/` prototype unchanged; product remains not production-ready.

## Session 62 — authenticated approval input bounds

- Hardened `AuthenticatedApprovalStore` canonical argument hashing: object-only JSON, string keys, finite numbers, depth <=64, <=20,000 nodes and <=256 KiB canonical payload.
- TTL must be a non-boolean integer in [1, 3600]; issue/consume timestamps must be finite numeric values.
- Added negative regressions for malformed values, key ambiguity, excessive nesting/size, TTL and clock inputs, and no mutation after rejected consume input.
- Commits: implementation `b8a88f0b27276083f59148f2501e8afeb8549ea1`; tests `40c4aaf2508d085dd25d0829f99831f4e909bfb3`; matrix `40579625d865e3c339e8be5a75e92c40f1d9341d`; session record `62d8c8b6ed34310efad7b97aa9ca44c51e8d4305`.
- Verification: GitHub writes/read-back only. Runtime pytest, Ruff, mypy, Docker and MCP acceptance tests were not run; no pass count claimed.
- Next: session-authenticated approval inbox with CSRF-bound approve/reject and durable audit; then run local regression and MCP integration suites.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; not production-ready.


## Session 64 — approval inbox keyset pagination — 2026-12-24

- Re-inspected current main (not the previously referenced automation branch; that branch ref was not found). Confirmed the approval store already provides bounded expiry/ticket keyset pages and the authenticated API returns a `next` cursor, but the browser inbox fetched only the first page and discarded that cursor.
- Implemented browser continuation using `URLSearchParams`, passing both `after_expires` and `after_ticket`; added a Load more control. Refresh still restarts at page one. Existing textContent-only rendering and session-bound CSRF decision calls are unchanged.
- Added a focused regression asserting cursor propagation and load-more UI.
- Alternatives: offset pagination (rejected: concurrent inserts shift rows); fetch all pending approvals (rejected: unbounded payload); consume existing keyset cursor (selected).
- Changed paths: `agent-platform/agent_platform/web/approval_inbox.py`, `agent-platform/tests/test_approval_inbox.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: UI `d6d634fbed5cae5e182fc776c8820dfa559a14ed`; regression `e0a7a6bb9e8c479c89448d0766282155987c6bb4`; matrix and this status record committed separately.
- Verification: GitHub API source writes and read-back succeeded. Runtime pytest, Ruff, mypy and browser E2E were not available through this connector; no test pass count claimed.
- Failure analysis: if a later page request fails, the current handler reports the error but clears the displayed list; this is a minor UX defect to fix. The UI is not yet tested against the mounted approval API in a running app.
- Benchmark impact: no coding benchmark run and no model quality/token/latency improvement claimed. This removes the first-page-only limitation in a security-sensitive operator workflow.
- Current public SDK check: official MCP Python SDK repository documents stdio, Streamable HTTP and SSE, OAuth client support, and a v2 migration guide; v2 is explicitly a distinct upgrade path. Keep the existing v1 pin until transport/auth compatibility tests are available. Source: https://github.com/modelcontextprotocol/python-sdk (checked 2026-12-24).
- Next milestone: preserve already-rendered approvals on pagination failure, then execute approval store/API/UI tests in a local checkout. Continue with mock MCP transport lifecycle acceptance tests. No hosted CI; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.


## Quality-gate record — 2026-12-25 (approval inbox pagination recovery)

- Re-inspected current `main`, not an assumed automation branch. Confirmed the prior approval-inbox keyset pagination work is present, but `load(true)` failure unconditionally called `root.replaceChildren()`, discarding already loaded approval cards. The cursor was not overwritten before successful fetch, so preserving it permits a safe retry.
- Changed the browser error handler to clear the list only on an initial-load failure. A later-page failure now preserves cards, Load more control and current cursor; retry reuses the same keyset cursor. Initial-load failure still clears stale UI.
- Added a focused regression assertion for the conditional clear behavior. Existing tests still assert cursor propagation and Load more UI.
- Alternatives: clear everything on every error (rejected: destroys valid operator context); reset cursor and restart (rejected: unnecessary duplicate reads and can shift the operator's position); preserve rendered state and cursor on append failure (selected).
- Changed paths: `agent-platform/agent_platform/web/approval_inbox.py`, `agent-platform/tests/test_approval_inbox.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `24c57941e88bc1820fa3ff30a503602371d0086a`; regression `3e3ee9667f4bfa6f3646951dbb21ed34cc4d9118`; matrix `3fb29ce7cea8b6f55bc35578c3014ca88a4178d5`; status record committed separately.
- Verification: GitHub API source updates succeeded. No checked-out Python/browser runtime is exposed by this connector; pytest, Ruff, mypy, API integration and browser E2E were not run. No pass count is claimed. Source/test read-back is the available verification and remains to be completed for this session's final gate.
- Security/recovery: no ticket arguments or hashes were added to the UI. Failed page requests do not mutate approval state or issue decisions. Retry remains a read-only list request. A server-side cursor expiry or stale ticket can still fail repeatedly and needs actionable recovery messaging in a later UX slice.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no model quality, token, latency, task-success or cost improvement claimed.
- Next milestone: execute the approval inbox/API/SQLite tests in a real checkout, add a browser test that forces page-two failure then retries, and continue MCP mock-server disconnect/reconnect acceptance tests. No hosted CI; curriculum and `workflow-platform/` prototype unchanged; not production-ready.

## Approval inbox concurrent pagination guard — 2026-12-25 (automation run 11)

- Inspected the existing standalone product at `agent-platform/`, including its approval inbox, API, MCP invocation tests, README and implementation matrix. Existing work confirms MCP writes fail closed on missing/failed audit sinks, approval tickets are operator/argument/catalog-bound and single-use, and tool timeouts do not auto-replay writes.
- Public MCP SDK check: official Python SDK v2.4.1 was released 2026-12-21. The product currently pins v1.30.1. No major-version bump was made: v2 is breaking, and the current HTTP adapter relies on explicit redirect behavior. Migration remains gated on contract/security tests.
- Implemented a browser inbox in-flight guard. Concurrent refresh/load-more requests are ignored; the Load more control is disabled during the request and restored on failure if still mounted. Later-page failure preserves existing cards and the keyset cursor for retry.
- Changed paths: `agent-platform/agent_platform/web/approval_inbox.py`, `agent-platform/tests/test_approval_inbox.py`, `agent-platform/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: `241f3f12498fc557c70f36f82671ded3a40c695e` (in-flight guard), `515dcdba7ea28f2970398b6dc6c825d14368214e` (regression assertion), `436358fb558ab1af6e0f005d49e944ad1065afb0` (matrix), `818c3d3de898786f4b56edf9c6c8907f6b7d1779` (README), followed by this status record.
- Verification: GitHub writes and source read-back succeeded. No local checkout or runtime is exposed by the connected GitHub tool; pytest, Ruff, mypy, browser E2E and Docker smoke tests were not run. No test pass count is claimed.
- Security/recovery: this change only serializes read-only inbox list requests. It does not change approval decisions, grants, ticket contents or dispatch. It prevents duplicate cursor fetches but does not prove real browser behavior; a browser test must force page-two failure, retry, and simulate double clicks.
- Benchmark impact: no general coding or Linux kernel benchmark was executed; no model/task/token/latency performance gain is claimed.
- Next milestone: run the approval inbox/API/session and MCP invocation suites in a local checkout; add a browser test for concurrent load-more and page-two failure/retry; then continue mock MCP disconnect/reconnect and provider protocol contract acceptance tests. No hosted CI was added; curriculum and `workflow-platform/` remain untouched; product remains experimental and not production-ready.
\n\n## Quality-gate record — 2026-12-25 (MCP mutation-risk floor)\n\n- Inspected the live catalog normalization and invocation gate. Found a permission downgrade gap: several common state-changing MCP tool names (for example add labels, assign, request review, resolve thread, unlock conversation, watch/star) were not included in the minimum mutation-risk inference. An operator override of `read` could therefore incorrectly classify these as read-only.\n- Expanded the conservative verb floor. Generic mutation verbs now require at least write approval; review, archive and already consequential verbs require consequential approval. Existing explicit read classification remains available for non-mutating tools. Server `readOnlyHint` remains unable to lower risk, and `destructiveHint` can only raise it.\n- Alternatives: rely only on MCP annotations (rejected: untrusted server metadata); default every tool to consequential (rejected: unusable and obscures risk distinctions); use a conservative name-based floor plus mandatory operator review/default-write (selected). This is defense-in-depth, not semantic proof.\n- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_mutation_risk_floor.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.\n- Commits: implementation `ef9147f171687fa99f533cf33563571b41812d8d`; regression tests `218b850645f6437d9b79b19d253995b734d114b5`; documentation commits follow.\n- Verification available this run: source and test commits accepted by GitHub; read-back and runtime tests remain to be completed. The GitHub connector cannot execute pytest, Ruff or mypy. No pass count is claimed.\n- Security cases considered: misleading readOnly annotations, explicit operator downgrade, ambiguous tool verbs, external side effects and arbitrary custom tool names. Unknown tools still default to write, but name heuristics cannot identify every custom mutation.\n- Benchmark impact: no general coding or Linux kernel benchmark run; no token/latency/task-success improvement claimed.\n- Next: add reviewed semantic risk metadata to the operator tool configuration and exercise these cases through the complete prepare/approve/invoke gate with a mock MCP server. Then execute full local test suite. No hosted CI; no curriculum or workflow-platform prototype changes; not production-ready.\n

## Quality-gate record — 2026-12-25 (MCP tool-name normalization)

- Re-inspected the default-branch MCP catalog, mutation-risk regression tests, status and implementation matrix. Existing inference split only underscores and hyphens, so dotted namespaces and camelCase names such as `github.setLabel` could evade the mutation-verb floor.
- Added a shared tokenizer for snake_case, kebab-case, dotted namespaces and camelCase. Added conservative mutation tokens for set/replace/rename/reset/move; invite and fork raise the floor to consequential. Pull-request creation and push-change phrases are recognized across normalized tokens.
- Added seven regression cases for camelCase and dotted MCP tool names. destructiveHint remains a one-way risk escalation; readOnlyHint cannot lower risk.
- Alternatives: trust server annotations (rejected); classify every tool consequential (too restrictive); normalize naming conventions and retain unknown-as-write (selected). Lexical inference is defense-in-depth, not a substitute for operator review.
- Changed paths: agent-platform/agent_platform/mcp/catalog.py, agent-platform/tests/test_mcp_mutation_risk_floor.py, agent-platform/STATUS.md, agent-platform/IMPLEMENTATION-MATRIX.md.
- Verification: GitHub source writes and read-back only. No local Python runtime was available; pytest, Ruff, mypy and integration tests were not executed. No pass count claimed.
- Benchmark impact: no coding or Linux kernel benchmark executed; no performance or task-success claim.
- Current MCP SDK check (2026-12-25): official Python SDK v2.4.1 is latest, published 2026-12-21; v2 is stable and v1 is maintenance-only. v2.4.1 adds bounded JSON decoding and logging/elicitation bounds. Keep the existing v1.30.1 adapter until transport, OAuth, cancellation and reconnect migration tests pass. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/v2/.
- Remaining risks: lexical heuristics cannot classify all custom tool semantics; authenticated approval UI, complete mock-server acceptance suite, remote egress enforcement and model-provider runtime probes remain incomplete.
- Next: run focused catalog tests in a real Python checkout, then integrate GitHub-shaped and local MCP fixture tests. No hosted CI; curriculum and workflow-platform prototype unchanged; not production-ready.


## Quality-gate record — 2026-12-25 (MCP workflow action risk patterns)

- Re-inspected the latest MCP catalog classifier, its parameterized regression suite, status and implementation matrix. Extended the conservative consequential-action phrase set to cover execute-workflow, run-job, start/trigger-pipeline, schedule-job, launch-workflow and rerun-workflow/job naming patterns. Existing token-level rules continue to cover deploy, deployment, push and dispatch.
- Added eight regression cases. The classifier remains a minimum risk heuristic, not authorization: exact grants and human approval remain required for consequential actions; tool descriptions and annotations remain untrusted.
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_mutation_risk_floor.py`.
- Commits: implementation `27208d6232a18f9926d10eb6ad4d007b6f2ab46c`; regression tests `b84ea2ad5dffe6b1e16c0ec03a0a6ae749c83e0f`.
- Verification: GitHub update succeeded and both files were fetched again; expected source phrases and all eight regression cases were present. No local Python runtime is available through the connector, so pytest/Ruff/mypy and MCP integration tests were not run. No pass count is claimed.
- Alternatives considered: classify every tool with generic verbs such as `run` as consequential (rejected: excessive false positives); depend only on server annotations (rejected: untrusted); add explicit workflow/job/pipeline phrase combinations while preserving grants and approvals (selected).
- Failure modes still open: naming heuristics cannot identify arbitrary opaque tool names or side effects hidden behind innocent names. Production policy must retain operator-reviewed per-tool risk and deny-by-default grants; approval must be enforced at invocation, not inferred from a name.
- Benchmark impact: no coding or Linux benchmark run; no success, latency, token or cost improvement claimed.
- Next: execute the expanded classifier tests in a real checkout, then complete MCP mock-server authorization/invocation tests including replay, concurrent use, stale catalog, cancellation, timeout and disconnect/reconnect. Continue provider contract tests and runnable coding workflow work.
- No hosted CI; no curriculum or `workflow-platform/` changes; not production-ready.


## Quality-gate record — 2026-12-25 (fail-closed audit for external writes)

- Re-inspected the live default-branch mcp/secure_dispatch.py, authenticated approval store and dispatch tests. Found a fail-open gap in the unified native/MCP dispatch path: a valid write approval could be consumed and the external operation invoked even when no audit sink existed or audit persistence failed. The MCP-specific invocation gate already failed closed, but this shared dispatch helper did not.
- Changed secure_dispatch so every non-read operation must persist an authorized audit event after consuming its one-time approval and before invoking the tool. Missing or failing audit sinks now raise DispatchDenied; the approval remains consumed to prevent replay after an ambiguous authorization attempt. Read-only behavior remains unchanged. Completion/denial telemetry remains best-effort so a post-side-effect logging failure cannot misrepresent an already-completed operation.
- Added two regression tests: missing audit sink blocks invocation and burns the ticket; failing audit sink blocks invocation. Updated successful write fixtures to supply an audit sink.
- Alternatives: best-effort audit for writes (rejected: external side effect can occur without durable authorization evidence); write to a local fallback file (rejected: introduces a second persistence authority and recovery semantics); require the configured configured audit sink before dispatch (selected).
- Changed paths: agent-platform/agent_platform/mcp/secure_dispatch.py, agent-platform/tests/test_secure_dispatch.py.
- Commits: implementation ccd85d01c3aeffd37915c890f596561928c66c1c; regression tests d3d2422bca1cab3c3b19d215d5df2f9c199aea5a.
- Verification: GitHub writes succeeded. Local pytest, Ruff, mypy and integration tests were not run because the connected repository environment does not provide a Python checkout/runtime. No test pass count is claimed.
- Failure semantics: the ticket is deliberately single-use and consumed before audit persistence. If the audit sink fails, the action is not dispatched; the operator must prepare and approve a new request only after audit storage recovers. A process crash after the authorization audit but before/after transport invocation remains an ambiguous external outcome and must not be auto-retried.
- Benchmark impact: no general coding or Linux kernel benchmark run; no quality/latency/token/cost improvement claimed. This closes a security prerequisite for safely evaluating real tool workflows.
- Next: exercise this behavior through the actual MCP mock server and authenticated browser approval flow; add crash-window/idempotency tests. Then resume provider contract tests and the runnable repository-aware coding workflow.
- No hosted CI; no curriculum or workflow-platform prototype changes; not production-ready.


## Quality-gate record — 2026-12-25 (single-use approval concurrency)

- Inspected the latest secure dispatcher, approval store, regression tests, implementation matrix and preceding session status before making changes. The approval store already uses SQLite `BEGIN IMMEDIATE` and a conditional `UPDATE ... consumed_at IS NULL`; however, no regression directly exercised simultaneous consumers of the same approval ticket.
- Added an eight-worker concurrency regression in `agent-platform/tests/test_secure_dispatch.py`. All workers race to consume one operator/server/tool/arguments/policy-bound ticket; the objective is exactly one consume and seven denials. This targets duplicate side effects at the authorization boundary rather than relying only on sequential replay tests.
- Alternatives: serialize calls only in the async dispatcher (rejected: does not protect multiple processes); rely on SQLite implementation without a test (rejected: concurrency invariant remains undocumented); add a cross-process regression against the existing transactional store (selected; no production code change needed).
- Changed paths: `agent-platform/tests/test_secure_dispatch.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Test commit: `79223a0e967616087d5d8ebde15a1c5410b9890b`. Matrix and status commits are recorded below after GitHub read-back.
- Verification: source and prior commits inspected through the connected GitHub repository app; source write succeeded. Local pytest, Ruff, mypy, type checks and integration tests were not executed because no checkout/runtime is exposed by the repository connector. No test pass count is claimed.
- Adversarial cases considered: duplicate parallel dispatch, stale policy hash, replay after audit outage, concurrent process access and cancellation. This test validates only atomic ticket consumption; it does not prove exactly-once behavior across a crash after the authorization audit but before/after the external server applies a side effect. Remote idempotency keys or reconciliation remain necessary for that boundary.
- Benchmark impact: no coding or Linux kernel benchmark executed; no task-success, token, latency or cost gain claimed.
- Public protocol check: official MCP Python SDK v2.4.1 was released 2026-12-21 and adds bounded JSON decoding and logging improvements. SDK v2 is the stable line (Python 3.11+) and supports stdio, Streamable HTTP and SSE. The product remains pinned to v1.30.1 intentionally pending a tested migration; do not upgrade solely on the release headline. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/v2/.
- Next smallest milestone: run the complete secure-dispatch and approval-store tests in a local checkout, then exercise simultaneous HTTP approval and MCP dispatch against the mock server. Continue provider protocol contract probes after that. No hosted CI; curriculum and workflow-platform prototype unchanged; not production-ready.


## Quality-gate record — 2026-12-25 (cross-connection approval race)

- Re-inspected the approval store and its existing two-thread regression. The store opens a fresh SQLite connection per operation and uses `BEGIN IMMEDIATE`, but the existing test had only two contenders and no synchronized start.
- Added a 16-worker barrier-synchronized test using 16 independently constructed `AuthenticatedApprovalStore` instances against one database file. It asserts one successful consume and fifteen denials.
- Alternatives: test only async tasks (rejected: synchronous SQLite calls do not create a meaningful async race); retain two unsynchronized threads (weak contention); synchronize independent connections across 16 workers (selected).
- Changed path: `agent-platform/tests/test_authenticated_approval.py`.
- Commit: `5f90c9bc1d1b1375ba041397cbfe0f58ac206be1`.
- Verification: GitHub update succeeded and the exact new test was fetched back. No local pytest/Ruff/mypy execution is available through the GitHub connector; runtime verification remains pending.
- Failure boundary: this verifies atomic ticket consumption across concurrent SQLite connections, not exactly-once delivery after a crash between authorization and remote side effect. Remote write idempotency/reconciliation remains required.
- Benchmark impact: no general coding or Linux kernel benchmark run; no measured quality, latency, token or cost gain.
- Next: run approval-store and secure-dispatch suites locally, then exercise concurrent dispatch through the authenticated approval API and mock MCP server. No hosted CI; curriculum and `workflow-platform/` remain untouched; not production-ready.


## Quality-gate record — 2026-12-25 (MCP SDK v2.4.1 probe hardening)

- Re-inspected the latest production MCP invocation gate, catalog cache, existing v2 experiment and protocol compatibility document. The v2 spike was pinned to 2.4.0 while the official SDK release page now identifies 2.4.1 (released 2026-12-21). The v2 probe CLI also accepted NaN and infinity because it checked only `timeout <= 0`; non-finite deadlines are unsafe/undefined configuration and should be rejected before any transport starts.
- Updated only the isolated experiment dependency to `mcp==2.4.1`; production remains on its separately pinned v1 adapter. Added `validate_timeout` requiring a finite numeric value in (0, 300], and validate it both at CLI parsing and at the async inspection boundary. Added offline regression tests for NaN, infinities, zero, negative, >300, bool/string inputs, valid boundary values, fingerprint changes for descriptions/annotations, stable ordering and duplicate tool-name rejection.
- Changed paths: `agent-platform/experiments/mcp-sdk-v2/pyproject.toml`, `probe.py`, `test_probe.py`, `README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: dependency pin `2601f4dcff8962b4a8acdf590e20b63fd16d1d1b`; timeout validation `9f64e53da84cb7be63d1108f2c06e65cbac1af07`; test file `c9dcbdc3b3da7929eb99a9f82ac36123efd1caf4`; isolated test dependency `59cbe1e0a0a252bc1f1057d9fb72a508ded5c47b`; README `d339e7a62f3cef64706029fad07c89a54c08cbfa`; matrix `4e9cc68537d4f5831b0d6750048976d4b43a8530`.
- Public checks on 2026-12-25: official Python SDK release history confirms v2.4.1 dated 2026-12-21 and v2 as stable; MCP current protocol revision is 2026-07-28. The SDK security advisory GHSA-rwrf-2pqf-9j8j affects 1.x <1.30.0 and 2.x <2.2.0; this product's production v1.30.1 and experiment v2.4.1 are above those fixed-version floors. Sources: https://github.com/modelcontextprotocol/python-sdk/releases, https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning, https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-rwrf-2pqf-9j8j.
- Verification: GitHub API writes succeeded. No local checkout, uv resolver or Python runtime was available through this connector; `uv lock`, `uv sync --extra dev`, pytest, Ruff, mypy and live stdio/HTTP negotiation were not run. No pass count is claimed; no lockfile generated.
- Alternatives: dependency-only upgrade (rejected: no regression signal); replace production SDK immediately (rejected: broad transport/OAuth blast radius); update isolated v2 probe and add offline boundary tests first (selected). No production MCP dependency change.
- Remaining risks: v2 experiment remains read-only and not integrated; OAuth, reconnect, cancellation, server fixture negotiation and remote egress tests remain incomplete. Current release security page also lists other advisories; full advisory-by-advisory compatibility review remains a release gate. Local-only guarantee and app deployment are not verified.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no performance, success, token or cost improvement claimed.
- Next: generate the isolated v2 lockfile and execute its tests in a real Python 3.11+ environment; then wire a local fixture server for 2025 and 2026 protocol discovery and test cancellation/reconnect. Continue provider capability contract suite and coding workflow delivery.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; product remains experimental and not production-ready.

## Quality-gate record — 2026-12-25 (MCP v2 catalog resource bounds)

- Re-inspected the latest repository status, v2 probe, and probe tests. The read-only v2 experiment normalized untrusted tool descriptions, schemas, output schemas and annotations recursively before fingerprinting, but had no explicit depth/node/serialized-size budget. A malicious server could advertise deeply nested or very large metadata and consume excessive CPU, memory or recursion depth during discovery.
- Added iterative pre-validation of normalized catalog metadata with maximum nesting depth 64, maximum 20,000 nodes, string-only object keys, finite numeric values and supported JSON-like values. Added a 1 MiB serialized catalog ceiling after canonical serialization. This is a client-side resource bound; it does not replace HTTP response/body limits or SDK parser limits.
- Added three offline regression tests for excessive nesting, node count and serialized size in experiments/mcp-sdk-v2/test_probe.py.
- Changed paths: agent-platform/experiments/mcp-sdk-v2/probe.py, agent-platform/experiments/mcp-sdk-v2/test_probe.py.
- Commits: implementation 82c07dd8d9e873f07fa92f986ad8803199217fcf; normalized-boundary correction e9c2fcaf73244789e3e1ba92aabaec135b17e6f3; regression tests a97d2f0d779f1ad77d311998cb771372868ebaaf.
- Verification: GitHub source writes succeeded. Local Python/uv runtime is unavailable through the connector; pytest, Ruff, mypy, lock generation and live MCP negotiation were not executed. No test pass count claimed.
- Alternatives: rely solely on SDK HTTP/parser limits (rejected: stdio and post-parse metadata still need host bounds); recursively catch RecursionError (rejected: does not bound wide structures or total bytes); iterative depth/node checks plus canonical serialized-size cap (selected).
- Remaining risks: SDK object conversion still occurs before normalized checks for some Pydantic values; the transport must enforce response byte limits before decoding. OAuth, full fixture integration, provider probes and runnable application remain incomplete.
- Public check on 2026-12-25: official MCP Python SDK release page identifies v2.4.1 as latest (2026-12-21); v2 is current stable and supports stdio, Streamable HTTP and SSE. References: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/v2/.
- Benchmark impact: no general coding or Linux kernel benchmark run; no performance or task-success claim.
- Next: run the v2 probe tests locally, then connect a credential-free local MCP fixture and verify discovery, malformed catalog handling, cancellation, timeout and reconnect. No hosted CI; curriculum and workflow-platform prototype unchanged; not production-ready.


## Quality-gate record — 2026-12-25 (pre-validation bounds for untrusted MCP schemas)

- Re-inspected the current SDK-v2 probe, its regression tests, status and implementation matrix. Found an ordering gap: catalog fingerprinting enforced depth/node/serialized-size bounds, but `validate_catalog_schemas()` called the recursive JSON Schema validator first. A deeply nested server-provided schema could therefore trigger recursion/resource exhaustion before the existing fingerprint guard ran.
- Moved the same iterative depth/node/non-finite/type validation in front of JSON Schema validation. Schema validation now reports bounded malformed metadata as a safe invalid-schema entry rather than allowing recursion errors to escape. No tool invocation is introduced; this remains discovery-only.
- Alternatives: validate recursively then fingerprint (rejected: guard is too late); replace JSON Schema validation with a custom validator (rejected: unnecessary compatibility risk); apply the existing iterative bounds immediately before schema validation (selected).
- Added regressions for deep and excessively wide schemas at the validation boundary.
- Changed paths: `agent-platform/experiments/mcp-sdk-v2/probe.py`, `agent-platform/experiments/mcp-sdk-v2/test_probe.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Verification: GitHub fetch/update/read-back only. No local checkout or Python runtime is available through this connector; pytest, Ruff, mypy, lock resolution and live MCP tests were not run. No test pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark run; no success/token/latency/cost improvement claimed. This closes a specific pre-validation resource-exhaustion path in the experimental discovery probe.
- Remaining risks: the probe is not production-integrated; official GitHub MCP is not configured; v2 transport, OAuth, DNS pinning, cancellation and multi-server acceptance tests remain outstanding.
- Next milestone: add the mock MCP fixture and exercise the v2 probe end-to-end, then wire catalog discovery into the existing external authorization gate. No hosted CI; curriculum and `workflow-platform/` remain untouched; not production-ready.

## Quality-gate record — 2026-12-25 (raw MCP catalog preflight)

- Re-inspected current `main`, the SDK-v2 probe, production catalog normalization, invocation gate, and status matrix. The SDK-v2 experiment already bounded its JSON-schema walk, but production `CatalogCache._normalize` copied raw dict tool metadata and serialized it before applying schema traversal bounds. A large/deep catalog could therefore consume memory/CPU before schema validation.
- Added an iterative preflight for raw JSON-compatible tool metadata before `deepcopy` or JSON encoding. It bounds depth (64), node count (20,000), aggregate string data (per-tool byte limit), rejects non-string keys/non-JSON values and non-finite floats. SDK model objects are converted using their typed `model_dump`, then preflighted before JSON encoding.
- Added five negative regressions: oversized text, excessive nesting, node exhaustion, cyclic Python fixture and non-finite numeric metadata. These tests are authored, not executed.
- Alternatives: rely only on JSON serialization exceptions (rejected: work happens before the bound and cyclic data can waste resources); only cap final encoded bytes (rejected: still traverses/allocates first); iterative raw-value preflight before copying/encoding (selected). This is a local in-memory boundary, not a replacement for HTTP body limits at ingress.
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_catalog_preflight.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `25970a422bd01ff9d0943b1f659354eca4698f45`; import fix `038c036e6c431052718982eb0716068df51b1e3a`; tests `1bc7c2864176c7bf5161335436012df49204a253`; matrix `4257932e3d7a1ba78f93cc87e1aed969486ff591`; status update follows.
- Verification: GitHub write responses only; source-level review performed. No local checkout/runtime is available through the connected repository interface, so pytest, Ruff, mypy, dependency checks and MCP acceptance tests were not executed. No pass count is claimed.
- Security review: malformed/untrusted metadata remains untrusted; no tool call is performed by catalog ingestion. This does not classify all tool semantics, enforce ingress body limits, or solve remote DNS/egress threats.
- Benchmark impact: no coding or Linux kernel benchmark executed; no task success, latency, token or cost improvement claimed.
- Current official MCP SDK check (2026-12-25): Python SDK v2.4.1 released 2026-12-21; v2.4.0 added OAuth client helpers and v2 is the current stable line. The production adapter remains explicitly on v1.30.1 while v2 stays isolated pending migration/transport tests. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/v2/.
- Next: run this new regression module and existing MCP catalog/invocation tests in a real checkout, then exercise local stdio discovery -> permission gate -> approval -> dispatch against the credential-free fixture. No hosted CI; curriculum and `workflow-platform/` prototype unchanged; not production-ready.

## Quality-gate record — 2026-12-26 (provider capability probe preflight)

- Re-inspected the current `agent-platform/` source and existing probe tests before applying the prior session's prepared patch. The earlier patch targeted a stale `src/agent_platform/` path; the live package is `agent_platform/`. Corrected the target rather than applying the patch blindly.
- Added preflight validation in `agent_platform/capability_probe.py` before any provider probe callback can execute. Provider/model/protocol identifiers must be non-empty strings of at most 128 characters. Context/output limits must be positive integers or None; booleans are explicitly rejected despite Python's bool-is-int relationship.
- Added 13 parameterized negative cases asserting malformed configuration raises ValueError and invokes zero probe callbacks.
- Updated `IMPLEMENTATION-MATRIX.md` to distinguish implemented source from runtime-pending verification.
- Alternatives considered: validate only in CapabilityProfile (rejected: happens after external probe side effects); validate in each provider adapter (rejected: duplicated and inconsistent); validate once at the orchestration boundary (selected: prevents any callback from running on invalid metadata).
- Security/reliability review: invalid model metadata cannot trigger outbound provider requests; validation is deterministic and side-effect-free. Existing probe timeout/cancellation behavior remains unchanged. No credentials, prompts or repository contents are added to diagnostics.
- Changed paths: `agent-platform/agent_platform/capability_probe.py`, `agent-platform/tests/test_capability_probe.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `013f7d6f437bfd1979be45397cef42335a783481`; tests `97067ce815348d5512494db27d368da8f8c641ad`; matrix `4761f2ab84196ead19666273e7c8578d3bfed439`.
- Verification: GitHub write responses confirmed each commit. Read-back and local execution were not available within this connector-only runtime; pytest, Ruff, mypy, security scan and Docker smoke test were not run. No test pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark run; no task-success, token, latency or cost improvement claimed. This hardens the provider-probe boundary only.
- Remaining risks: model/provider protocol contract tests, trace classification and MCP approval-dispatch security still need local runtime execution. Full installable application, UI, VS Code extension, sandbox, transitive lockfile and release gates remain incomplete.
- Next milestone: inspect MCP invocation gate for authorization/approval race and cancellation semantics; add focused regression tests before further SDK migration. Keep the MCP SDK v1.30.1 pin until the v2.4.1 transport/OAuth migration matrix is executed.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-26 (MCP terminal audit under repeated cancellation)

- Re-inspected the current MCP invocation gate, regression suite and implementation matrix. The dispatcher already audited timeouts and cancellation, but the cancellation handler awaited the audit sink directly. A second cancellation while that sink was suspended could interrupt the only terminal record after a tool call had been dispatched.
- Added _record_terminal(...), which runs the terminal outcome audit in its own task and shields it from repeated caller cancellation. The original cancellation propagates only after the audit task reaches a terminal state. Applied to the post-dispatch cancellation branch; no change to pre-dispatch authorization or approval semantics.
- Added a deterministic async regression: block the cancellation audit, cancel the caller a second time, verify the invocation remains pending, release the sink, then assert cancellation propagates and the audit event records the correct outcome. This test uses a read tool to isolate audit durability from approval-ticket behavior.
- Alternatives: leave direct await (rejected: repeated cancellation can lose the event); suppress cancellation indefinitely (rejected: violates caller cancellation); shield only one await (rejected: repeated cancellation can interrupt it); loop over shield until audit task completes, then propagate (selected).
- Changed paths: agent-platform/agent_platform/mcp/invocation.py, agent-platform/tests/test_mcp_invocation.py, agent-platform/IMPLEMENTATION-MATRIX.md.
- Commits: implementation b2414da4800dd53e52f8677949b1fd7a7d2f7fb2; regression 6f2dc9c330b0ec792396a4e617405a117cf4642e; matrix 81557ad4002dd6a3abba3c44c4df6c716f3160b9.
- Verification: GitHub writes succeeded and implementation, regression and matrix were fetched back. No Python runtime is available through the repository connector; pytest, Ruff, mypy, dependency/security scans and Docker smoke tests were not executed. No test pass count is claimed.
- Failure boundary: terminal audit remains best-effort if the configured sink itself fails (existing _record behavior warns for non-required events). This change prevents caller cancellation from aborting the audit attempt; it does not make a non-durable sink durable, nor establish whether a remote write completed after timeout/cancellation.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed. No hosted CI added; curriculum and workflow-platform prototype unchanged.
- Next milestone: run the MCP invocation, approval, concurrency and provider contract suites in a real Python 3.11+ checkout; then add an integration test against the local MCP fixture that exercises cancellation through the actual transport lifecycle. Product remains experimental and not production-ready.

## Quality-gate record — 2026-12-27 (strict MCP grant callback contract)

- Inspected current MCP invocation gate and recent grant-revocation tests. Python does not enforce the GrantCheck bool annotation; truthy non-boolean callback values could be interpreted as authorization.
- Added _has_grant and routed all authorization checks through it. Only literal True authorizes; integer, string, list and mapping values fail closed.
- Added four parameterized negative cases. They assert denial, no transport invocation and a denied audit event.
- Alternatives: trust type annotation (rejected); bool coercion (rejected); identity check against True (selected).
- Changed paths: agent-platform/agent_platform/mcp/invocation.py, agent-platform/tests/test_mcp_grant_revocation.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Commits: initial implementation a9c94903b2830dead3b90c7ad02b3243ac60ad5b; tests b99e18cd8285f661f2416cf4f844b5a889bfb441; constructor correction 460301ad4f2e435f8de5f3d0b83d867de8c4bcf2. The first implementation had an indentation defect, detected by immediate source read-back and corrected; the final constructor assignments were restored and helper moved outside __init__.
- Verification: GitHub source/test fetch and structural read-back completed. No local Python runtime; pytest, Ruff, mypy, install and smoke checks not run. No test pass count claimed.
- Benchmark impact: none measured.
- Remaining risk: strict callback typing does not make cross-process revocation atomic; a versioned grant lease/contract remains future work.
- Next: execute the MCP invocation/grant regression tests in a local checkout, then continue real MCP server integration and provider contract testing.
- No hosted CI; curriculum and workflow-platform prototype unchanged; not production-ready.


## Quality-gate record — 2026-12-27 (MCP invocation syntax and trust-boundary correction)

- Re-inspected the default-branch implementation and prior run's grant-revocation work. Source read-back exposed a malformed same-line docstring after the _record_terminal signature, which makes invocation.py fail Python parsing. The prior run's statement that constructor structure was corrected was not sufficient: this later helper still contained a syntax defect.
- Fixed the function signature/docstring newline and changed GrantCheck's return annotation from bool to object. The callback is an untrusted runtime boundary; its declared type must not imply that Python enforces the contract. _has_grant continues to authorize only the literal True singleton.
- Changed path: agent-platform/agent_platform/mcp/invocation.py. Commit: 16b58ef548514e8ae9b8fd6f834780cae47ae0e2.
- Verification: fetched the committed file again and confirmed the docstring is on its own indented line and GrantCheck returns object. No local interpreter/checkout was available; py_compile, pytest, Ruff, mypy, install and smoke tests were not run. No runtime pass is claimed.
- Design alternatives: (1) retain bool annotation and rely on convention (rejected: Python does not enforce it); (2) coerce truthy values (rejected: unsafe authorization); (3) annotate the external callback as object and enforce identity with True at runtime (selected). The docstring syntax issue is fixed directly rather than obscured by formatting tooling.
- Failure/recovery note: malformed source prevented every runtime path from loading, including the grant tests. The syntax check must become an explicit first-stage quality gate before behavioral tests. If tests still fail after parsing, classify separately as orchestration/security regression rather than treating source read-back as verification.
- Benchmark impact: none measured; no model or Linux kernel benchmark run.
- Next: run compileall/py_compile first, then the focused invocation/grant tests, followed by the full MCP security suite in a real checkout. Continue MCP transport integration only after the baseline package parses.
- No hosted CI added; curriculum and workflow-platform prototype unchanged; product remains experimental and not production-ready.


## Quality-gate record — 2026-12-27 (MCP grant callback type contract)

- Inspected the latest `invocation.py`, grant-revocation regressions, package metadata and MCP protocol compatibility record. The runtime correctly accepted only literal `True`, and negative tests covered truthy non-boolean values, but the public `GrantCheck` alias had been widened to `object`. That contradicted the callback contract and weakened static checking for every adapter implementation.
- Changed `GrantCheck` to `Callable[[str, str, str, str], bool]`. Runtime authorization remains strict (`is True`); the annotation does not replace runtime enforcement.
- Alternatives: retain `object` (rejected: obscures the intended interface); use a Protocol returning `object` (rejected: same loss of static contract); restore `bool` while preserving strict runtime validation (selected).
- Changed paths: `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commit: source `6d0fb766fb2d0004604a220cbcd9080fc9ab47cf`; documentation commits follow.
- Verification: GitHub update accepted. Local Python compilation, pytest, Ruff and mypy were not available through this connector; no runtime pass count is claimed. Next verification is the focused grant-revocation and invocation test suite in a real checkout.
- Benchmark impact: none measured; no coding or Linux kernel benchmark executed.
- Remaining risk: static typing and runtime behavior are not yet verified together by mypy/pytest. Remote side effects that begin before cancellation/revocation still require outcome reconciliation.
- Next: establish a runnable local quality gate and run the complete MCP grant, approval, timeout, cancellation and malformed-output suite; then continue the v2 dual-track transport test matrix.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; no production-readiness claim.



## Quality-gate record — 2026-12-27 (MCP SDK v2 output-schema contract)

- Inspected the current SDK v2 isolated probe, its tests, package boundary and implementation matrix before changing code. The probe already validates advertised input and optional output schemas, but the offline tests did not directly prove output-schema invalidation or rejection. A malformed output schema could therefore regress without a focused assertion.
- Added three tests: output-schema changes alter the catalog fingerprint; malformed output JSON Schema is reported as an output-schema failure; valid input/output schemas produce no validation errors.
- Alternatives: migrate the production MCP dependency to v2 immediately (rejected: transport/auth/redirect/approval integration tests are still missing); expand the custom stateless transport (rejected for this slice: it does not prove SDK-v2 behavior); strengthen the isolated official-SDK v2 probe contract first (selected).
- Changed paths: `agent-platform/experiments/mcp-sdk-v2/test_probe.py`, `agent-platform/experiments/mcp-sdk-v2/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: test `5872689faf23396a1f5d9470ae1c88cfeaf87da8`; probe documentation `30a942185701b65d545560e5145d34dae2af0d91`; implementation matrix `359f91c84fe765d648f271da9a1466adeffaa7c6`.
- Verification: GitHub writes succeeded. The modified test and documentation were subsequently fetched for read-back. No Python runtime/checkout is available through the connector; pytest, compileall, Ruff, mypy, lockfile resolution, SDK v2 server integration and live transport smoke tests were not run. No runtime pass count is claimed.
- Failure/recovery analysis: malformed schema metadata is untrusted and can trigger recursive validator paths; the probe applies depth/node/size bounds before JSON Schema validation and reports only tool name, schema direction and exception type. This test slice does not validate remote authorization, cancellation, reconnect or transport behavior.
- Benchmark impact: none measured; no model benchmark or Linux kernel task was executed. No claim of improved task success, token use or latency.
- Next concrete milestone: add an in-memory SDK v2 server integration test for discovery, schema validation and pagination, then exercise the shared host-side authorization gate against the v2 connection before considering production dependency migration.
- No hosted CI added; the curriculum and `workflow-platform/` prototype remain untouched. Product remains experimental and not production-ready.


## Quality-gate record — 2026-12-27 (provider capability limit consistency)

- Inspected the latest repository commits, capability probe runner, capability profile, probe tests, README and implementation matrix before changing code.
- Found an inconsistent provider contract: both `context_limit` and `output_limit` were individually validated as positive integers, but a profile could advertise an output cap larger than the model's declared total context window. This produces an impossible configuration and could mislead downstream token budgeting.
- Added the same fail-closed invariant to `CapabilityProfile` construction and `CapabilityProbeRunner.run()`. The runner rejects it before any provider callback is invoked.
- Alternatives: silently clamp output_limit (rejected: changes operator intent and hides provider misconfiguration); preserve both values (rejected: impossible profile); reject the inconsistent pair (selected).
- Regression tests cover direct profile construction and prove no probe callback runs for invalid limits.
- Changed paths: `agent-platform/agent_platform/provider_capabilities.py`, `agent-platform/agent_platform/capability_probe.py`, `agent-platform/tests/test_capability_probe.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `8d8e4b051fa1b2cd2bf4d17015e60cfe760ca357`; probe preflight `e80b16b07f428042115d6c1b189743c01a5f7115`; tests `0d7eb6fc537177c5af9c264f1471b1a9014b07a7`; matrix `158ccde9e22fb166901ddf23b7d7711fe59141d8`. Status commit follows.
- Public protocol check (2026-12-27): official MCP Python SDK release page still lists v2.4.1, published 2026-12-21, as latest. The official SDK v2 docs require Python 3.11+ and describe v1 as maintenance-only. No new SDK release since the prior check. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Verification: GitHub fetch/update/read-back are available; local pytest, Ruff, mypy, dependency resolution and runtime smoke tests were not run. No test pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no success, latency, token or cost improvement claimed. This change prevents impossible capability metadata and stops network probes for invalid configurations.
- Remaining risks: no runtime verification; the provider adapter must define whether its context limit represents total tokens or input-only tokens. The product still lacks its complete runnable web/backend/VS Code delivery and a transitive lockfile.
- Next: run `pytest -q tests/test_capability_probe.py tests/test_capability_probe_limits.py`, then Ruff/mypy and provider protocol contract tests in a real checkout. Do not change the MCP v1 production pin until the v2 transport/security matrix runs.
- No hosted CI; curriculum and `workflow-platform/` prototype unchanged; no production-readiness claim.

## Quality-gate record — 2026-12-27 (bounded diagnostic metadata)

- Inspected current main and read the diagnostic serializer plus regression suite. Found recursive redaction bounded depth, list cardinality and string length, but Mapping values were copied without a field-count limit. Untrusted metadata could therefore create arbitrarily large diagnostic records.
- Bounded mapping traversal to 100 entries, key strings to 256 characters, redacted secret-bearing keys and added a truncation marker. Used itertools.islice so the redactor does not materialize the complete mapping first.
- Alternatives: truncate serialized JSON after the fact (rejected: may cut secrets/JSON structure); cap only values (rejected: map cardinality and keys remain unbounded); bound mapping traversal and key size before output (selected).
- Added regression coverage for a 1,501-entry mapping, an early authorization field and a 1,000-character key. Runtime tests were not executed.
- Changed paths: agent-platform/agent_platform/diagnostics.py, agent-platform/tests/test_diagnostics.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Commits: implementation e73aca99c3a634b38ae3121d2f21e76a8e6e746f; tests d0a8837f7343be95a3a631ad6d15a710175322e7 and f8c0975c803d539d89cf3392ad9608e05210386e; matrix and status follow.
- Public MCP check (2026-12-27): official Python SDK releases list v2.4.1 (2026-12-21) as latest; v2 is stable and v1 maintenance-only. v2 requires Python 3.11+ and supports stdio, Streamable HTTP, SSE and OAuth client functionality. Production dependency remains pinned to v1.30.1 pending compatibility tests. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Verification: GitHub reads, updates and subsequent read-back are available. pytest, Ruff, mypy, dependency resolution and runtime smoke tests were not run; no pass count is claimed.
- Benchmark impact: none measured; no coding or Linux kernel benchmark run, and no token/latency/cost claim.
- Remaining risks: truncation is insertion-order based; callers should pass stable mappings for reproducible snapshots. Full app, lockfile, runtime verification and MCP v2 migration remain outstanding.
- Next: run pytest -q tests/test_diagnostics.py and the complete quality gate in a real checkout; then proceed with provider tool-call contract tests and MCP SDK v2 in-memory discovery/pagination tests.
- No hosted CI; curriculum and workflow-platform prototype unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-28 (MCP SDK v2 opaque tool pagination)

- Inspected the latest SDK v2 in-memory fixtures, experiment metadata, implementation matrix and prior status. The previous slice covered tool discovery and schema validation but did not exercise a server that actually emits multiple pages. The SDK's high-level MCPServer fixture always returns one page, so it cannot falsify cursor handling.
- Added a low-level SDK v2 Server fixture whose tools/list handler returns three one-tool pages with deliberately opaque cursors. The test drives the official high-level Client, passes each next_cursor unchanged, and asserts all tools arrive in order and the server sees exactly the expected cursor sequence.
- Alternatives: test only the one-page MCPServer behavior (rejected: misses pagination); unit-test a hand-written cursor loop without a protocol server (rejected: does not validate wire/client behavior); use low-level Server with opaque cursors and the official Client (selected).
- Changed paths: agent-platform/experiments/mcp-sdk-v2/test_inmemory_servers.py and agent-platform/IMPLEMENTATION-MATRIX.md.
- Test commit: f4d22ae81cc4470442b1b48d84a38eaeb0880d6e. Matrix update committed separately.
- Verification: fetched the updated test file from GitHub and confirmed the three-page fixture and opaque cursor assertions are present. No Python checkout/runtime is exposed through the GitHub connector; pytest, Ruff, mypy and compileall were not run. No runtime pass count is claimed.
- Current public compatibility check (2026-12-28): official MCP Python SDK release page lists v2.4.1, published 2026-12-21, as latest; official docs specify Python 3.11+ and show Client.list_tools(cursor=...) for pagination. The SDK documentation states ordinary MCPServer returns all tools in one page, while real pagination requires a low-level Server handler. Sources: https://github.com/modelcontextprotocol/python-sdk/releases ; https://py.sdk.modelcontextprotocol.io/client/ ; https://py.sdk.modelcontextprotocol.io/advanced/pagination/.
- Security/recovery: cursors are opaque and must be passed through unchanged; never parse or synthesize them. The test includes an invalid-cursor server failure path, but no production loop/reconnect behavior is claimed. A malicious server could repeat a cursor indefinitely; production catalog collection still needs a maximum-page/deadline guard before enabling arbitrary remote catalogs.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed.
- Next: add a bounded production catalog pagination collector with repeated-cursor detection and tests, then route the collected catalog through the existing host-side schema/grant/approval boundary. Keep production SDK v1.30.1 pinned until transport, OAuth and authorization compatibility tests pass.
- No hosted CI added; curriculum and workflow-platform prototype unchanged; product remains experimental and not production-ready.


## Quality-gate record — 2026-12-28 (bounded MCP SDK v2 catalog pagination)

- Re-inspected the latest SDK v2 probe, integration fixture, README, implementation matrix and status. The integration fixture proved the SDK client could page, but the actual read-only probe called `list_tools`, `list_resources` and `list_prompts` only once, silently missing subsequent pages on servers that paginate.
- Added a shared bounded collector and wired all three catalog operations through it. It passes opaque cursors unchanged, includes the last page, rejects repeated/empty/non-string cursors and malformed item collections, and caps each catalog at 100 pages and 10,000 items by default. The existing overall probe deadline bounds total elapsed time.
- Alternatives: keep first-page-only discovery (rejected: incomplete tool visibility); unbounded loop (rejected: hostile server can cause resource exhaustion); bounded generic pagination shared across all list methods (selected: protocol-correct, compact and testable).
- Changed paths: `agent-platform/experiments/mcp-sdk-v2/probe.py`, `agent-platform/experiments/mcp-sdk-v2/test_probe.py`, `agent-platform/experiments/mcp-sdk-v2/README.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Implementation commit: `7e1f0d950b37a6d4033f9b8950d7869bdfe55c4f`; tests: `d6b077292a0eb7c5377e02be656699e0d030bfd3`. Documentation and status updates committed separately.
- Verification: GitHub source read-back and commit metadata are available; local pytest, Ruff, mypy, py_compile, dependency installation and Docker smoke tests were not run because no repository checkout/runtime is exposed. No test pass count is claimed.
- Adversarial cases covered by authored tests: repeated cursor loop, cursor type corruption, invalid page collection, page exhaustion and item exhaustion. Overall timeout remains the external deadline; per-page cancellation and transport reconnect remain outside this isolated probe.
- Benchmark impact: no coding or Linux kernel benchmark was run; no task-success, token, latency or cost improvement claimed. This is catalog completeness and denial-of-service hardening, not an agent benchmark result.
- Remaining risks: catalog fingerprinting still occurs after full bounded collection; catalog contents are not yet integrated with production host cache invalidation or authorization refresh. SDK v2 remains isolated, and no live GitHub MCP server is configured.
- Next: run the isolated pytest suite in a clean Python 3.11+ environment, then connect the bounded collector to the production catalog-cache boundary and test invalidation on server capability changes. No hosted CI; curriculum and workflow-platform prototype unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-28 (approval ticket restart integration)

- Re-inspected the latest catalog persistence implementation, invocation gate and SQLite approval store. The previous run tested catalog fingerprints across restart, but did not prove the complete approval path would reject a previously approved write before reaching a transport.
- Added `tests/test_mcp_approval_restart_integration.py`: it creates a real SQLite approval ticket, approves it, reconstructs the catalog as a restarted backend would, then attempts invocation using the old ticket. The required invariant is a PermissionError and exactly zero transport calls.
- Alternatives considered: test only fingerprint inequality (insufficient because it bypasses approval consumption and invocation); mock the approval store (insufficient because it misses durable ticket persistence); use both real SQLite stores with a fake transport (selected).
- Changed path: `agent-platform/tests/test_mcp_approval_restart_integration.py`.
- Commit: `3957ccae3901b0c1b2ac9ef62f920f89dc7a5d72`.
- Verification: GitHub create-file succeeded. Runtime pytest was not run because this connected repository environment does not provide a checkout/runtime. No pass count is claimed.
- Run locally: `cd agent-platform && pytest -q tests/test_mcp_approval_restart_integration.py tests/test_mcp_catalog_persistence.py tests/test_mcp_catalog_revision_approval.py tests/test_mcp_invocation.py`.
- Benchmark impact: no model or coding benchmark executed; no measured task-success/token/latency improvement claimed. This adds an end-to-end negative security regression for durable approval freshness.
- Remaining risks: the SQLite catalog store remains optional and must be instantiated with the same shared path in production composition; worker/deployment epoch semantics still need a documented multi-worker lifecycle. Full suite, lint and concurrent worker tests remain pending.
- Next: wire durable catalog storage into the actual application composition and define a deployment-scoped epoch shared across workers; then execute the focused suite in a real checkout.
- No hosted CI; no curriculum or prototype changes; product is not release-ready.


## Quality-gate record — 2026-12-28 (shared deployment epoch configuration)

- Re-inspected the latest app factory, catalog persistence tests, package metadata and implementation matrix. The application accepted an explicit deployment epoch, but did not read the documented deployment environment setting. A multi-worker operator could therefore omit the argument and silently fall back to process-unique epochs, causing workers in one deployment to invalidate each other's approval fingerprints.
- Updated the FastAPI app factory to read `AGENT_PLATFORM_CATALOG_DEPLOYMENT_EPOCH` when the explicit argument is absent. An explicit argument takes precedence. The environment value is non-secret and must be identical across workers in one deployment and changed for each deployment. Without it, single-worker process-unique behavior remains fail-closed.
- Added an app-factory regression proving two application instances read the same configured deployment epoch.
- Alternatives: silently retain process-unique default (rejected for multi-worker usability); hard-require a deployment epoch for every app construction (rejected because single-worker local development remains supported); explicit argument with environment fallback and documented single-worker fallback (selected).
- Changed paths: `agent-platform/agent_platform/web/app.py`, `agent-platform/tests/test_web_app.py`.
- Commits: app `b96312d20973c850533e9491bc247e81384fbe99`; regression test `fe80397d32ad42df8c755ae036ff05e7778c58d1`.
- Verification: GitHub writes succeeded and read-back is the available repository verification. Python tests, Ruff, mypy, migration tests and Docker smoke tests were not run; this connected GitHub environment does not expose a local checkout/runtime. No test pass count is claimed.
- Current public MCP check (2026-12-28): the official `2026-07-28` protocol is stateless at the transport layer, requires per-request protocol metadata, and removes the initialize/initialized handshake and protocol session header. It defines `server/discover`, cacheable deterministic list results and pagination. This reinforces that deployment identity and approval freshness belong in the host's durable policy layer, not in assumptions about a transport session. Sources: https://modelcontextprotocol.io/specification/2026-07-28 ; https://modelcontextprotocol.io/specification/2026-07-28/changelog.
- Benchmark impact: no coding or Linux kernel benchmark executed; no model quality, token, latency, cost or task-success improvement claimed. This reduces a deployment-configuration footgun in the approval freshness boundary.
- Remaining risks: SQLite catalog metadata stores digests/generations, not full discovered tool schemas; each worker must still obtain fresh discovery and populate its in-memory catalog. Shared SQLite storage requires local filesystem locking semantics; multi-host network filesystems remain uncertified. MCP registry/host composition and real concurrent worker integration tests remain outstanding.
- Next: wire the app's catalog into the MCP registry/transport lifecycle, then test concurrent refresh, worker restart and approval invocation against two mock MCP servers. No hosted CI; curriculum and workflow-platform prototype remain untouched; product is not production-ready.


## Quality-gate record — 2026-12-28 (host-scoped stdio MCP factory)

- Inspected the latest default branch, app factory, registry, stdio SDK adapter, connection protocol, app tests and package metadata. The app-owned registry still had no first-party safe factory; the injectable factory boundary left each embedding host to implement executable and workspace policy itself.
- Added AllowlistedStdioConnectionFactory. It requires absolute existing executable files, canonicalizes the command allowlist, fixes each server to the host-selected workspace, rejects server-supplied workspace overrides, and relies on the adapter's independent cwd containment and bounded argv validation. Wired it into create_app only when both mcp_allowed_commands and mcp_workspace_root are explicitly configured. A caller-provided factory remains highest priority; omitted policy still fails closed.
- Security review found the stdio adapter passed no explicit environment. An absent environment can inherit the host process environment, which may contain model/provider credentials. Updated StdioServerParameters(env={}) so MCP subprocesses receive no inherited secrets by default. Per-server environment and secret references are not yet implemented; this is safer than forwarding the host environment.
- Alternatives: keep requiring every embedding host to write a factory (too easy to get path policy wrong); allow any configured executable (unacceptable process-execution boundary); add a narrow absolute-path allowlist plus fixed workspace and empty environment (selected). Remote HTTP remains a separate factory/egress policy and is not enabled by this slice.
- Changed paths: agent-platform/agent_platform/mcp/stdio_factory.py, agent-platform/agent_platform/mcp/sdk_client.py, agent-platform/agent_platform/web/app.py, agent-platform/tests/test_stdio_factory.py, agent-platform/tests/test_web_app.py, agent-platform/README.md, agent-platform/IMPLEMENTATION-MATRIX.md.
- Commits: factory f7f6700605f4ca4c18bd0320192cbf7ba780c271; app wiring 6b14f83b9e2d9f38ff9550d54b85815df157d865; factory tests 82a60d2a35fedb67214848caec53ce0e48360106; app tests 02a26216aa4fb7ab64b7e5bd78615465b7ead9eb; child environment isolation 4ddfa2f4a96ec4a096cefcd7ddb48eb7e2dbefa0; environment regression 8aadd7907b29b5ca9f061fb0bef6726781119e32. Documentation and matrix/status updates committed separately.
- Current public SDK lookup (2026-12-28): official MCP Python SDK v2.4.1 was published Dec 21; PyPI provenance records Dec 23. v2 is current stable; v1 is maintenance-only and receives critical security fixes. v2 supports stdio, Streamable HTTP, SSE, OAuth client functionality and both protocol eras. Production remains on v1.30.1 until a full host/transport/approval compatibility suite is executed. Sources: https://github.com/modelcontextprotocol/python-sdk/releases ; https://py.sdk.modelcontextprotocol.io/ ; https://pypi.org/project/mcp/.
- Verification: GitHub writes succeeded. Runtime tests, Ruff, mypy, dependency installation and Docker smoke tests were not run because the connected repository interface does not provide a local checkout/runtime. No pass count is claimed. Final source read-back will be completed in this run.
- Failure/recovery cases authored: executable not allowlisted; relative executable allowlist; server attempts workspace override; cwd escapes workspace; host environment must not leak to subprocess; app factory rejects half-configured policy.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no model quality, task success, token, latency or cost improvement claimed.
- Remaining risks: stdio config is not persisted; environment allowlisting/secret references are unavailable; no UI, reconnect supervisor or process resource limits beyond SDK timeout/argv bounds; remote HTTP requires its own safe factory; SDK v1-to-v2 migration pending.
- Next: add a real local mock MCP server fixture and verify connect/discover/call/disconnect through the registry with the approval gate, then add the second GitHub-shaped mock and failure injection. Do not claim external GitHub credentials configured.
- No hosted CI; curriculum and workflow-platform prototype untouched; product remains experimental and not production-ready.


## Quality-gate record — 2026-12-28 (real stdio MCP process acceptance)

- Re-inspected the latest default branch, status and implementation matrix, allowlisted stdio factory, SDK adapter, registry and existing factory regressions. The prior tests mocked the SDK subprocess context and proved configuration safety, but did not start an actual MCP child process or exercise protocol discovery and registry shutdown/reconnect.
- Added `tests/test_mcp_stdio_e2e.py` using the pinned official Python MCP SDK's FastMCP server in a real child process. The first test connects through AllowlistedStdioConnectionFactory and MCPServerRegistry, discovers a read-only ping tool, invokes it and verifies registry shutdown. The second disconnects and reconnects to a fresh child process and rediscovers the tool.
- Alternatives: mock stdio context (rejected: no wire/process coverage); use in-memory SDK client/server (rejected for this acceptance because it cannot validate OS process lifecycle); spawn a real stdio server under the existing executable/workspace allowlist (selected). The test accesses the registry's private entry only to exercise the current low-level connection call because a public registry invocation facade is not yet implemented; production tool dispatch must continue through MCPInvocationGate.
- Changed paths: `agent-platform/tests/test_mcp_stdio_e2e.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: test creation `504049ed6720dd0c080c5abe28886d29289cda12`; read-only fixture correction `e37339eb208a4a12541f0bfb2daae246447b54a3`; matrix update recorded separately.
- Verification: source reads and GitHub commits are available; final read-back is pending. No local Python runtime/checkout is exposed through the connected repository interface, so pytest, Ruff, mypy and process-level smoke tests were not executed. No runtime pass count is claimed.
- Current public SDK check (2026-12-28): official MCP Python SDK v2.4.1 is current; it was released Dec 21 and PyPI provenance records Dec 23. SDK v2 is stable, Python 3.11+, supports stdio/Streamable HTTP/SSE and OAuth client support; v1 is maintenance-only. The product remains pinned to v1.30.1; this test deliberately targets that current application dependency rather than silently migrating. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Security/recovery cases: real process starts with empty environment, fixed workspace, allowlisted absolute Python executable, bounded timeout, graceful shutdown and clean reconnect. This does not yet test hostile stdout, server crash mid-call, cancellation, timeout expiry, repeated cursor, secret redaction through server output, or write approval end-to-end.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, latency, token or cost improvement claimed. This adds real subprocess protocol coverage to the MCP acceptance path.
- Remaining risks: tests are authored but not run; direct connection call bypasses the invocation gate in this fixture and is explicitly test-only. No public registry invocation facade, persisted server config, remote OAuth, or GitHub server integration is complete.
- Next: execute the focused suite in a clean checkout, then add a public registry dispatch method that always delegates to MCPInvocationGate and run a two-server mock suite (local server plus GitHub-shaped credential-free server). Do not claim real GitHub access is configured.
- No hosted CI; curriculum and workflow-platform prototype unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-28 (real stdio approval boundary)

- Re-inspected the latest `agent-platform/` source, MCP invocation gate, catalog, registry, stdio factory and existing real-subprocess tests before changing code.
- Added `tests/test_mcp_stdio_approval_e2e.py`: a real local MCP stdio child exposes a file-writing tool; the test asserts invocation without approval is denied and creates no file, approves an exact argument-bound ticket, verifies the write occurs, then verifies ticket replay is denied. Registry cleanup is in `finally`.
- Alternatives considered: only mock the connection (does not verify wire/process); test approval gate separately (does not verify end-to-end stdio dispatch); real stdio child with a filesystem-observable effect (selected). This test does not touch GitHub or external services.
- Changed paths: `agent-platform/tests/test_mcp_stdio_approval_e2e.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Test commit: `268633fefa3a89183c07c29e783d0c02e4acafbb`; matrix and status updates follow.
- Verification available in this run: GitHub repository metadata and current source inspection; test source commit succeeded. Runtime pytest, Ruff, mypy, subprocess execution and Docker smoke tests are not exposed by this connected repository environment, so no runtime pass count is claimed.
- Security notes: test asserts no side effect before approval and single-use replay rejection. Remaining gaps include actual per-tool UI approval, cancellation during write dispatch, ambiguous remote outcome handling, secret-redaction coverage and the official GitHub MCP server; no GitHub credentials are configured by this test.
- Current public SDK check (2026-12-28): official MCP Python SDK v2.4.1 was released Dec 21 on the stable v2 line; v1 is maintenance-only. v2 speaks MCP revision 2026-07-28, including stateless discovery/request metadata, while retaining compatibility with earlier client revisions. The production project remains pinned to v1.30.1 pending an executed migration/conformance suite. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no general coding or Linux kernel benchmark run; no performance or task-success claim.
- Next: add secret-redaction and malformed-result tests to the same two-server local MCP acceptance harness, then verify all tests in an executable checkout. Preserve no-hosted-CI policy and keep all product files under `agent-platform/`.


## Quality-gate record — 2026-12-28 (approval E2E audit prerequisite correction)

- Re-inspected the latest default-branch status, implementation matrix, approval-gated real-stdio test, invocation gate and package metadata. Found that the newly authored end-to-end write test constructed MCPInvocationGate without an audit sink. The production gate intentionally requires a durable pre-dispatch audit sink for writes, so the test would be denied after ticket consumption rather than exercise a successful approved write.
- Corrected the test fixture to supply an explicit asynchronous audit sink and assert the expected approval_denied, write_authorized and succeeded events. This preserves the fail-closed production behavior; it does not weaken the audit requirement or add a fake production default.
- Alternatives: make audit optional (rejected: breaks the pre-dispatch authorization invariant); bypass the invocation gate in the test (rejected: no longer tests the security boundary); inject a recording audit sink into the real stdio test (selected).
- Changed paths: agent-platform/tests/test_mcp_stdio_approval_e2e.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Test correction commit: 00ef9be7e7ca781b498ed3481b12414f3e336ff3. Matrix and status updates committed separately.
- Verification: GitHub file fetch, exact-blob update and subsequent read-back are available. Python runtime, pytest, Ruff, mypy and Docker are not exposed in this connector session; no runtime pass count is claimed.
- Current public MCP lookup (2026-12-28): official Python SDK v2.4.1 is current stable v2, released 2026-12-21; Python 3.11+; v2 supports stdio, Streamable HTTP, SSE and OAuth client support; v1 remains maintenance-only. The production package remains pinned to v1.30.1 until a deliberate compatibility migration is tested. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: no coding or Linux kernel benchmark executed; no agent success, latency, token or cost improvement claimed.
- Remaining risks: this is a source-level correction only; the end-to-end test still needs execution in a clean checkout. Post-invocation audit remains best-effort by design, and remote write outcome can be unknown after timeout/cancellation. MCP UI, provider capability contracts and complete product runtime remain outstanding.
- Next: run the real stdio approval test locally; then add dispatcher-level concurrent ticket replay coverage and a separate credential-free GitHub-shaped MCP server fixture. Continue with model capability probes after the MCP security gate.
- No hosted CI added; curriculum and workflow-platform prototype untouched; product is not production-ready.


## Quality-gate record — 2026-12-28 (MCP stdio audit-outage regression)

- Re-inspected the latest approval-gated stdio acceptance test, invocation gate, app-owned registry and implementation matrix. The previous end-to-end case proved a successful durable-audit callback was required, but did not exercise the critical outage branch against a real subprocess.
- Added a real stdio subprocess regression with an audit sink that raises on `write_authorized`. The test asserts the external tool is not dispatched, no workspace file appears, and the already-consumed approval ticket cannot be replayed. This protects against duplicate side effects after an authorization-audit failure.
- Alternatives: test only the audit helper (rejected: misses the real transport boundary); test only an in-memory fake connection (rejected: misses subprocess lifecycle); use the actual stdio fixture with an injected failing audit sink (selected).
- Changed paths: `agent-platform/tests/test_mcp_stdio_approval_e2e.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: test `8925a4ed32c2c44603a4033fbe4e9d2138008569`; matrix `04a0caedf850b55cf7e63297ecbfdee9827f204f`; status follows.
- Verification: GitHub source writes succeeded. No Python checkout/runtime is available through this connector, so pytest, Ruff, mypy, package install and Docker smoke tests were not executed. No runtime pass count is claimed.
- Current public compatibility check (2026-12-28): official MCP Python SDK v2.4.1 was released 2026-12-21 and is the current stable v2 line; v2 supports Python 3.11+, stdio, Streamable HTTP, SSE and OAuth client support. v1 is maintenance-only. Product remains pinned to v1.30.1 pending a tested migration; the current pin is an explicit migration risk. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: no general coding or Linux kernel benchmark run; no task-success, token, latency or cost improvement claimed. The new regression strengthens failure-path coverage for the MCP authorization boundary.
- Remaining risks: test execution is pending; production audit durability depends on the configured audit sink; GitHub MCP is not configured; full two-server, OAuth, timeout, cancellation and reconnect acceptance remain incomplete.
- Next milestone: execute the full MCP approval and stdio integration suite in a Python checkout; then close the two-server GitHub-shaped mock acceptance gap and begin provider protocol contract tests. No hosted CI added; curriculum and prototype directories unchanged; product is not production-ready.


## Benchmark runner progress — 2026-12-28 (Session 75)

- Added `benchmarks/linux-kernel-driver/runner.py`, a Python-standard-library offline runner that validates the fixed v1 task manifest and prepares detached worktrees from an operator-provided checkout only when HEAD exactly matches the immutable pinned SHA.
- The runner rejects malformed manifest identity/version/task ordering/score weights, enabled network or commit/push policy, wrong source SHA, overlapping source/workspace paths, and existing workspaces. It does not clone/fetch, execute task-provided commands, commit, or push.
- Added `tests/test_linux_kernel_benchmark_runner.py` for valid manifest, pinned-SHA mismatch and existing-workspace refusal. Updated benchmark README and added Session 75 record.
- Verification: GitHub connector create/update and subsequent source read-back only. Python/pytest/Ruff/mypy/compileall and real worktree execution were unavailable; runtime pass count is not claimed.
- Benchmark impact: establishes a deterministic pinned-checkout preparation path; no task execution, model scores or pass rates yet.
- Remaining gaps: no synthetic fixtures, reviewed validators, task execution loop, aggregation, repeated-run statistics or provider comparison. The MCP SDK remains pinned to v1.30.1 pending an isolated v2 adapter spike.


## Quality-gate record — 2026-12-28 (benchmark manifest fail-closed validation)

- Re-inspected Session 75 runner, manifest and tests. The validator could raise uncaught type errors for malformed policy/weight values, accept booleans as numeric weights, and trust any syntactically valid SHA supplied by a modified manifest, silently changing the benchmark source snapshot.
- Added explicit policy/task object checks, finite nonnegative numeric weights excluding booleans, and a hard-coded immutable Linux source SHA check. Added negative CLI tests for malformed policy type, boolean score weight and altered source SHA. Corrected task-order error formatting.
- Alternatives: trust manifest SHA (rejected: mutable baseline); hash the JSON only (rejected: adds key/signature lifecycle); enforce the known immutable SHA and validate untrusted types before use (selected).
- Changed paths: `agent-platform/benchmarks/linux-kernel-driver/runner.py`, `agent-platform/tests/test_linux_kernel_benchmark_runner.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: runner `771f47cd280e7c3fcf6ed96c90fe33b195d8bf44`; tests `98953ee0d4b84d354d9e7108a4093bdd563731a8`; matrix and status updates follow.
- Verification: GitHub source inspection and writes only. No Python runtime is exposed; pytest, Ruff, mypy, compileall and real worktree preparation were not run. No runtime pass count claimed.
- Current public MCP check: official Python SDK v2.4.1 remains current (GitHub release dated 2026-12-21); v2 is the stable line and v1 maintenance-only. Product remains pinned to v1.30.1 pending a separately tested migration. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: improves fixed-source reproducibility and malformed-manifest rejection. No benchmark task was executed and no model score, latency, token or cost improvement is claimed.
- Remaining risks: no Python execution; pinned Linux checkout/build absent; fixtures and reviewed validators absent; full MCP acceptance and product runtime checks pending. No hosted CI; curriculum and workflow-platform prototype unchanged; product not production-ready.
- Next: add credential-free GitHub-shaped MCP mock to the existing stdio harness and cover discovery, schemas, pagination, disconnect/reconnect; execute the focused suite in a real Python environment.


- Follow-up hardening: avoid converting arbitrarily large JSON integers to float during finite-weight checks; only apply `math.isfinite` to actual float values. Added a non-finite float regression. Commits: runner `fc5249e26d345c9d69e753da92b83c2e763c1607`; test `0e3822ecee6d9076884c1a4995fb364ff5faaa8b`.


## Quality-gate record — 2026-12-28 (MCP stdio timeout input hardening)

- Re-inspected the latest app-owned MCP registry, allowlisted stdio factory, SDK adapter, and real subprocess tests. Found that timeout validation used comparisons only: NaN passed both `<= 0` and `> 300` checks, and booleans were accepted as integers. This could pass an invalid deadline into `asyncio.wait_for` and weaken bounded execution assumptions.
- Added finite numeric validation (reject bool, non-numeric, NaN, infinity, non-positive and >300s) at both factory construction and low-level connection construction. The duplicate check is deliberate defense in depth: app configuration fails at startup, and direct adapter use remains guarded.
- Added 11 parameterized negative cases across factory and connection constructors.
- Alternatives: rely on factory validation (rejected: direct adapter construction bypasses it); validate only at SDK call time (rejected: late failure after configuration); validate at both public policy boundary and low-level adapter (selected).
- Changed paths: `agent-platform/agent_platform/mcp/sdk_client.py`, `agent-platform/agent_platform/mcp/stdio_factory.py`, `agent-platform/tests/test_mcp_stdio_e2e.py`.
- Commits: SDK adapter `b4435505b19d8501424be001795e37540a3fcd94`; factory `cf3996ec1018ce7fa389cb27c01084e576ab42e4`; regression tests `b846f9466e57d194d0664a3f2a6ad670c9e1b56a`.
- Verification: all three final files fetched from GitHub after commits. Python/pytest/Ruff/mypy unavailable in connected repository runtime; no test pass count claimed.
- Public lookup (2026-12-28): official MCP Python SDK v2.4.1 remains current; v2 is stable and v1 is maintenance-only. v2.4.1 includes bounded JSON decoding and other protocol hardening. This supports keeping the v2 migration on the roadmap, but does not change this stdio timeout fix. Sources: https://github.com/modelcontextprotocol/python-sdk/releases (v2.4.1 published 2026-12-21) and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no coding or Linux benchmark executed; no task-success, latency, token or cost change claimed.
- Remaining risks: factory command resolution still has a filesystem TOCTOU window if an allowlisted executable path is replaced after construction; child env is intentionally empty and per-server secret injection is not yet implemented; runtime tests remain pending.
- Next: pin executable identity at launch (or launch via an immutable trusted path policy) and add regression for symlink/path replacement; then run MCP stdio and approval integration tests in a real Python environment. Continue provider capability probes after MCP boundary hardening.


## Quality-gate record — 2026-12-28 (MCP executable replacement detection)

- Re-inspected the current stdio factory, low-level SDK adapter, timeout regressions and application lifecycle. The allowlist previously compared resolved path strings only. An executable replaced atomically at the same path after factory initialization could therefore inherit the old allowlist entry.
- The factory now pins the executable's device/inode identity when the allowlist is constructed, rejects identity changes when a connection is requested, and passes the expected identity to the low-level connection. The low-level adapter rechecks identity immediately before entering the SDK stdio transport. Added an atomic-replacement regression test.
- Alternatives: (1) path-string allowlisting only (rejected: path replacement); (2) re-stat only at factory call (rejected: larger time gap before process launch); (3) pin identity and recheck both at factory and immediately before SDK spawn (selected). Residual limitation: the SDK transport does not expose a descriptor-based exec/pass_fds contract here, so a narrow OS-level race remains between final stat and process exec. This is mitigation, not a complete elimination of TOCTOU.
- Changed paths: agent-platform/agent_platform/mcp/stdio_factory.py, agent-platform/agent_platform/mcp/sdk_client.py, agent-platform/tests/test_mcp_stdio_e2e.py.
- Commits: factory e55a902dbd0c7efb99b16b8b76f4c26a237554d8; low-level pre-spawn recheck ec14ff80e4f2ce0e663a8fed565a837ed3e43b38; replacement regression 5618579213b09f484a797d4636ee8148ed24a7b1.
- Verification: source changes committed; read-back follows. No Python checkout/runtime is exposed in this session, so pytest, Ruff, mypy, and real subprocess tests were not executed. No runtime pass count is claimed.
- Current public MCP SDK check (2026-12-28): official Python SDK v2.4.1 remains latest, published Dec 21 on GitHub and Dec 23 on PyPI. v2 is the stable development line; v1 receives maintenance/security fixes. v2 supports Python 3.11+, stdio, Streamable HTTP, SSE and OAuth. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no benchmark executed and no performance improvement claimed. This reduces risk of allowlisted executable substitution.
- Remaining risks: narrow path-stat-to-exec race; environment configuration and secret references remain disabled; remote Streamable HTTP and OAuth remain incomplete; two-server acceptance suite and runtime quality gates remain pending. The MCP v1.30.1 pin remains a migration risk.
- Next: add a secure per-server environment grant model without inheriting process environment, then complete local + GitHub-shaped mock server acceptance tests. Continue model capability probes and contract tests after MCP boundary work.
- No hosted CI; educational curriculum and workflow-platform prototype unchanged; product is not production-ready.

- Follow-up lifecycle correction: moved the pre-spawn executable identity check before opening the AsyncExitStack, so a rejected replacement cannot leave an entered-but-unclosed stack. Commit: dd2fd1901a2849261de58d3c883b7debd04409c.


## 2026-12-28 — Linux benchmark task-schema hardening

- Strictly validate the exact six task fields, bounded prompt/identity text, allowed task modes, non-empty bounded acceptance oracles, and unique allowlisted failure categories. This prevents unreviewed manifest fields from being mistaken for executable instructions by future benchmark consumers.
- Added four negative tests for extra fields, empty acceptance, unknown categories, and oversized prompts. Changed: `benchmarks/linux-kernel-driver/runner.py`, `tests/test_linux_kernel_benchmark_runner.py`.
- Commits: `a11080de52b939f120b87abef23c619c54861bf5`, `bed60ab5678b3c7db5ed4be635eb7fd88e766fb1`, `1b5917a1e0aa0be970a900434e49f2dcc761aa9b`.
- GitHub read-back verified. Python runtime unavailable; pytest/Ruff/mypy not run. No benchmark score claimed. Next: add LKD-01 synthetic fixture and reviewed validator, then run in a real checkout. Product remains experimental, not production-ready.


## Engineering run — 2026-12-28 (benchmark isolation claim and MCP supply chain)

- Re-inspected the default-branch runner, tests, status, matrix, stdio factory/client and MCP supply-chain guide before changing files.
- Corrected a misleading benchmark preparation field: creating a detached Git worktree does not enforce OS/network isolation. Preparation output now reports `network=not_enforced_by_runner`; external writes remain marked not permitted by the runner. Added a regression test for this explicit metadata contract.
- Updated the MCP server supply-chain baseline against the official signed v2.10.0 release (2026-12-25, commit `aeb33c4`): filesystem 2.6.0, fetch 2026.12.25, git 2026.12.25. v2.10.0 fixes GHSA-wmqp-mjqx-wrvr in mcp-server-git, where Git error text could disclose credentials in remote URLs. The official release page lists the package versions and fixed range through 2026.12.18.
- Changed paths: `agent-platform/benchmarks/linux-kernel-driver/runner.py`, `agent-platform/tests/test_linux_kernel_benchmark_runner.py`, `agent-platform/docs/MCP_SERVER_SUPPLY_CHAIN.md`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: runner `245c61b7e5116feb2e677422a0d1a5df403c8bcb`; regression test `07c3d760c6eb751706ad8a4d22f74d5bd311ade6`; supply-chain review `778937ad4e8a9776f5f51a8cb8c7f1feec909d41`; matrix and status updates recorded in their GitHub responses. All five final files are fetched again after updates for read-back verification.
- Alternatives: leave misleading `network=disabled_by_runner` metadata (rejected); remove all safety metadata (rejected because it loses the external-write statement); explicitly distinguish runner guarantees from external sandbox enforcement (selected). This avoids false assurance in benchmark reports.
- Verification: GitHub source reads, writes and read-back only. Python/pytest, Ruff, mypy, dependency installation, server launch and Docker smoke tests were not executed in this connector session. No runtime pass count is claimed.
- Current public MCP check (2026-12-28): specification 2026-07-28 is current. It is stateless, removes initialize/session handshake, adds optional `server/discover`, carries protocol/capability metadata per request, adds MRTR, and standardizes cache hints on paginated list responses. The official Python SDK latest is v2.4.1 (2026-12-21); v2 is current stable and v1 is maintenance-only. SDK v2 does not yet implement the Tasks extension per its roadmap. Sources: https://modelcontextprotocol.io/specification/2026-07-28 ; https://github.com/modelcontextprotocol/python-sdk/releases ; https://github.com/modelcontextprotocol/python-sdk/blob/main/ROADMAP.md .
- Benchmark impact: no benchmark tasks executed and no performance/task-success improvement claimed. This fixes an inaccurate security guarantee only.
- Remaining risks: actual network isolation still requires a configured container/VM or external egress enforcement; benchmark runner does not implement it. MCP registry persistence/transport lifecycle and end-to-end two-server acceptance remain incomplete. SDK v2 production migration remains pending; do not claim GitHub MCP is configured.
- Next milestone: implement a reproducible sandbox execution boundary (container profile with no network by default and workspace-only mounts), then run the focused benchmark runner tests and MCP stdio approval/reconnect/cancellation acceptance suite in a real Python checkout. Continue provider capability probes after the security boundary.
- No hosted CI added; educational curriculum and workflow-platform prototype remain unchanged; product remains experimental, not production-ready.

## Engineering run — 2026-12-28 (application-owned MCP registry shutdown regression)

- Re-inspected the latest default-branch status, implementation matrix, Linux benchmark runner, MCP SDK v2 probe, application factory, registry lifecycle and web application tests.
- Added an application lifespan regression proving that FastAPI awaits the app-owned MCP registry shutdown hook. This closes a test-coverage gap around the lifecycle integration added in the preceding run; it does not claim the test has executed.
- Changed paths: agent-platform/tests/test_web_app.py, agent-platform/IMPLEMENTATION-MATRIX.md.
- Commits: test 57fd9fe5f8e559736a0aeb7215a74da253e26625; matrix 7dba61a597dbb1e69b8bff12f05f1126e7a3fd94.
- Current public MCP lookup (2026-12-28): official Python SDK v2 is the stable line and targets protocol revision 2026-07-28; v2 Client supports stdio, Streamable HTTP and SSE, with OAuth client support documented. SDK v1 remains a maintenance line. Product production dependency remains pinned to v1.30.1 while isolated v2 probe is pinned to 2.4.1. Sources: https://py.sdk.modelcontextprotocol.io/whats-new/ and https://py.sdk.modelcontextprotocol.io/.
- Verification: GitHub writes and subsequent read-back only. No Python runtime is available in this connected environment; pytest, Ruff, mypy, Docker smoke tests and benchmark execution were not run. No runtime pass count is claimed.
- Benchmark impact: none measured. This adds lifecycle regression coverage, not benchmark execution or task-success evidence.
- Remaining risks: app-level registry configuration is not durable; no OAuth lifecycle; full two-server acceptance suite incomplete; web UI, coding workflow, Docker installation and VS Code extension remain unfinished.
- Next milestone: execute the registry/app lifecycle and approval-boundary test suite in a real checkout; then complete typed persistent MCP configuration and provider/model protocol contract tests. No hosted CI added; curriculum and workflow-platform prototype unchanged.

- Durable MCP configuration follow-up: `SQLiteMCPConfigStore` adds typed, secret-free stdio config CRUD and is composed by the app factory. Tests added for CRUD, validation, secret-field exclusion and app exposure. Commits: `4639cfc9fc422dcc6e8f89c40cbf0936473003c3`, `6805663b23417a934ecc40e30e8a24d778e0bc80`, `323bba76de93ce160ce2dffce82bc27de199de1e`, `7b9a079b8ea47379b301d4c341681ac6228a8f9d`. Runtime verification pending; no pytest/Ruff/mypy/Docker result claimed. HTTP config, OAuth/secrets, startup hydration and settings API remain incomplete.

- Follow-up resource-lifecycle review: explicitly close SQLite connections in config-store operations (the sqlite3 connection context manager commits/rolls back but does not itself close the connection). Commit: `31a9bcb43e9b0bdc083e1618015d63b5458b7143`. Runtime verification remains pending.


## Quality-gate record — 2026-12-29 (MCP SDK v2 argument boundary)

- Re-inspected the current SDK v2 adapter, its regression suite, implementation matrix and status history. The adapter already bounded pagination and timeout values, but passed arbitrary Python objects and unbounded JSON payloads from model/tool arguments into the transport. This left an avoidable memory/serialization and schema-boundary risk.
- Added a transport-independent argument preflight: requires a mapping with string keys; permits only JSON-compatible scalar/container values; rejects non-finite floats, cyclic references, depth above 64, more than 20,000 nodes and encoded payloads above 256 KiB. Validation occurs before invoking the MCP client. The transport receives a detached top-level dict.
- Added negative regression cases for NaN, non-string keys, arbitrary objects and oversized payloads; assertions verify the transport was not called.
- Alternatives: rely solely on SDK/Pydantic schema validation (rejected: it occurs beyond this adapter and does not guarantee bounded pre-serialization); serialize first and then check size (rejected: may allocate/recursively traverse hostile data before bounding); iterative bounded preflight followed by canonical JSON encoding (selected).
- Changed paths: agent-platform/agent_platform/mcp/sdk_v2_compat.py; agent-platform/tests/test_mcp_sdk_v2_compat.py; agent-platform/IMPLEMENTATION-MATRIX.md; agent-platform/STATUS.md.
- Commits: implementation 3c35bfb4fe34af8f754a1501820920a8b6bdf03c; regression tests 6bcc22e1e20db7019600c8d0a7e76ebc4a3bb57c. Matrix and status updates follow.
- Verification: GitHub source inspection, commits and read-back only. This connected environment has no repository checkout/runtime; pytest, Ruff, mypy, SDK v2 interoperability, Docker smoke tests and benchmark runs were not executed. No runtime pass count is claimed.
- Public MCP check on 2026-12-29: official Python SDK v2.4.1 remains latest stable release (published 2026-12-21). v2 requires Python 3.11+, has breaking changes from v1, and docs explicitly recommend an upper bound below 2 for consumers not migrated. v2 adds bounded JSON decoding and truncates formatted Rich log messages to 4096 characters. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: no coding or Linux kernel benchmark executed; no task-success, latency, token or cost improvement claimed. Security improvement is preventive input bounding only.
- Remaining risks: this adapter is still isolated from production registry wiring; actual SDK v2 client semantics are not runtime-verified. Argument schema validation and authorization must still execute in the host policy layer. Global identity tracking currently rejects repeated references as well as cycles, a conservative compatibility restriction. No GitHub MCP credentials/configuration are asserted.
- Next: run the SDK v2 adapter contract tests in a real Python 3.11+ checkout, add an in-process real SDK server test, then connect the adapter through the existing fail-closed registry factory with permission and approval gates intact. Continue provider capability probes and the Linux benchmark baseline without claiming results.


## Quality-gate record — 2026-12-29 (MCP SDK v2 shared-reference cycle validation)

- Re-inspected the default branch and confirmed the prior patch's source and test base blobs still matched exactly. The defect was real: a global visited set classified a repeated acyclic object reference as a cycle, even though JSON encoding duplicates shared subtrees.
- Shipped a focused fix in `agent-platform/agent_platform/mcp/sdk_v2_compat.py`: iterative DFS now tracks only containers on the active traversal path and removes identities on exit. Dict/list/tuple aliases are accepted; active-path recurrence remains rejected. Existing depth, node-count, non-finite-number, key-type and 256 KiB payload limits are preserved.
- Added regression cases in `agent-platform/tests/test_mcp_sdk_v2_compat.py` for shared dict, list, tuple and nested references, plus direct, indirect and tuple/list cycles.
- Alternatives: (1) global visited set (rejected: false positives on aliases); (2) recursive traversal (rejected: risks Python recursion exhaustion); (3) iterative enter/exit DFS with active-path identity set (selected: preserves bounds and avoids recursion).
- Changed paths: `agent-platform/agent_platform/mcp/sdk_v2_compat.py`, `agent-platform/tests/test_mcp_sdk_v2_compat.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`.
- Commits: implementation `3713ba4dee929216f1daa59218c666b279cb88e5`; regression tests `a292ec7ef4a9ac04b4a6b43f2b3c679dcdd3faef`; matrix `9f1c361f07b7952ac92bb9666ec48ac7b164bfa5`.
- Verification: GitHub writes succeeded. No Python runtime is available through the connected GitHub environment; pytest, Ruff, mypy and smoke tests were not run. No runtime pass count is claimed.
- Security/recovery review: traversal remains iterative and bounded; cycles fail before serialization/transport; shared references are encoded normally. No transport invocation occurs when validation raises. The original object graph is not mutated.
- Current public SDK lookup (2026-12-29): official Python SDK v2.4.1 is the latest stable 2.x release, published 2026-12-21; it includes bounded JSON decoding and bounded elicitation multi-select validation. SDK v2 requires Python 3.11+ and supports stdio, Streamable HTTP, SSE and OAuth client APIs. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed.
- Remaining risks: the production host remains on SDK v1; SDK v2 transport, OAuth, registry and full two-server acceptance remain experimental/incomplete. The focused test suite and release gates require a real checkout/runtime.
- Next: close the integration gap by wiring SDK v2 transport into the shared registry/invocation gate behind explicit transport policy, then execute the focused suite locally. Preserve fail-closed grants, approval and audit checks.


## Quality-gate record — 2026-12-29 (cycle-aware MCP catalog preflight)

- Re-inspected the latest default-branch MCP catalog preflight, existing cyclic-fixture regression, SDK v2 adapter and recent commits. Existing preflight bounded cycles by allowing repeated traversal until the 20,000-node limit. This was fail-closed but wasteful and misclassified cycles as generic node exhaustion; it also did not explicitly prove that shared acyclic schema fragments remain valid.
- Updated both raw catalog preflight and schema-reference traversal to track container identities only along the active DFS path. Direct and indirect cycles now fail immediately with an explicit error; shared acyclic subtrees remain accepted. Traversal remains iterative and retains depth, node, string-byte and external-reference limits.
- Alternatives: (1) retain node-count exhaustion (safe but wasteful and ambiguous); (2) global visited set (rejects valid shared subtrees); (3) active-path identity tracking (selected: detects cycles without rejecting DAG-shaped schemas).
- Changed paths: `agent-platform/agent_platform/mcp/catalog.py`, `agent-platform/tests/test_mcp_catalog_preflight.py`.
- Commits: implementation `64031d11df62f2b60449d963d711dccc4d83f963`; regression tests `b7ce8246cd5671305855abcdb512547ae02c219c`.
- Verification: GitHub source writes and final read-back of both implementation, regression tests, matrix and status succeeded. Runtime pytest, Ruff, mypy and Docker checks are unavailable through the GitHub connector and were not run. No runtime pass count claimed.
- Current public MCP check (2026-12-29): official Python SDK v2.4.1 remains the latest release, dated 2026-12-21; v2 is the current stable line, requires Python 3.11+, and supports stdio, Streamable HTTP, SSE and OAuth client support. SDK v1 is maintenance-only; keep the product's v1.30.1 pin until a migration test suite covers transport, auth, cancellation, discovery and error behavior. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: no model or repository-task benchmark executed; this hardens the MCP untrusted-catalog boundary and improves early cycle rejection. No task-success, latency or token improvement claimed.
- Remaining risks: app configuration persistence, OAuth lifecycle, resource/prompt discovery, reconnect supervision, two-server acceptance tests and full runtime verification remain incomplete. GitHub MCP credentials/server are not configured or claimed.
- Next: run this regression in a real checkout, then wire and test the first-party allowlisted stdio manager against the mock local server and a separately configured GitHub MCP server.
- No hosted CI; curriculum and workflow-platform prototype untouched; no production-readiness claim.


## 2026-12-29 — MCP completion-audit outage semantics

- Fixed `MCPInvocationGate._record_completion`: once a remote operation has returned successfully, failure to persist the post-dispatch completion event now emits a visible `RuntimeWarning` while preserving the successful tool result.
- Kept the pre-dispatch `write_authorized` audit mandatory and fail-closed. The single-use approval remains consumed; a retry with the same ticket is denied.
- Added regression `tests/test_mcp_invocation.py::test_completed_write_result_survives_completion_audit_outage`.
- Rationale: reporting a completed remote write as a failed tool call can induce an agent/user retry and duplicate an irreversible side effect. This change does not claim durable completion audit; a transactional outbox remains future work.
- Verification: GitHub source edits and read-back only. Python/pytest/Ruff/mypy/Docker were not executable through the connected repository interface; runtime verification is pending.


## Quality-gate record — 2026-12-29 (bounded audit outbox delivery)

- Re-inspected the active MCP hardening branch, outbox implementation, invocation gate, app composition and current product status. The SQLite outbox already persisted stable event IDs and recovered expired leases, but it would reclaim an audit event indefinitely. A poison event could consume worker capacity forever and starve later audit records.
- Added a validated `max_attempts` limit to `SQLiteAuditOutbox.claim` (default 5, allowed 1–100). Expired leases retain the same event ID and increment attempts; once the configured limit is reached, the audit event transitions to terminal `failed` and is no longer claimed. This is strictly an audit-delivery retry policy and never retries the external operation represented by the event.
- Added regressions for exhaustion after lease expiry, stable operation ID preservation, and invalid retry limits.
- Alternatives: unlimited at-least-once retries (rejected: poison-event starvation); immediate terminal failure on first delivery issue (rejected: transient outage recovery); bounded same-event-ID delivery attempts with explicit terminal failure (selected).
- Changed paths: `agent-platform/agent_platform/mcp/audit_outbox.py`, `agent-platform/tests/test_mcp_audit_outbox.py`.
- Commits: implementation `d95e45d16dd2dd6a49ef02d78d4b4a358674507d`; regression tests `47fe94bdd574828c4c7716d8857227bf34bb38ae`.
- Verification: GitHub source writes succeeded. Final source/test read-back and branch comparison are performed for this run. No Python runtime is exposed through the GitHub connector; pytest, Ruff, mypy, concurrency tests and Docker smoke tests were not executed. No runtime pass count is claimed.
- Current public MCP lookup (2026-12-29): official Python SDK v2.4.1 remains current stable 2.x (released 2026-12-21); SDK v2 supports the 2026-07-28 protocol revision, stdio, Streamable HTTP, SSE and OAuth client APIs. SDK v1 is maintenance-only. Keep product's v1.30.1 pin until migration tests cover transport redirects, OAuth, catalog schema, approval and cancellation. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task success, token, latency or cost improvement claimed.
- Remaining risks: outbox is not yet wired into invocation audit sink; there is no supervised relay worker, downstream idempotent consumer, dead-letter inspection UI, or process-crash integration test. Audit outbox delivery is at-least-once, not exactly-once. External action execution remains separate and must never be retried based on an audit lease.
- Next: integrate the outbox as a durable invocation audit sink with stable operation/event IDs, then add a supervised bounded relay and restart/concurrency failure-injection tests. Do not add hosted CI; keep curriculum and workflow-platform unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-29 (MCP audit outbox lease fencing)

- Re-inspected the active branch, outbox implementation, invocation gate, outbox tests and status matrix. Found a concurrency defect: a relay worker whose lease expired could later call finish(event_id, ...) after another worker reclaimed the same event. Because acknowledgement was keyed only by event ID and dispatched state, the stale worker could complete the newer worker's lease.
- Added per-claim opaque lease tokens. Each claim rotates the token; finish now requires the exact token and atomically matches event ID, dispatched state and current token. A stale worker can no longer acknowledge a newer claim.
- Added additive SQLite migration for the lease_token column so existing outbox databases upgrade without destructive recreation. New claims retain stable event IDs and operation IDs; only the relay lease identity changes.
- Added regressions for stale-worker acknowledgement rejection and migration of a pre-token schema.
- Alternatives: database row lock held during delivery (rejected: long transactions and lock contention); timestamp-only fencing (rejected: collisions/clock ambiguity); fresh opaque token per lease with conditional acknowledgement (selected).
- Changed paths: agent-platform/agent_platform/mcp/audit_outbox.py, agent-platform/tests/test_mcp_audit_outbox.py, agent-platform/IMPLEMENTATION-MATRIX.md, agent-platform/STATUS.md.
- Commits: implementation 52f8e14d899670d305e23da7e28fdf52345fb079; initial regression tests 0129f00e4a501ea60b94107daa706e81898618b8; migration regression and matrix/status updates follow.
- Verification: GitHub source reads and writes only. Runtime pytest, Ruff, mypy, SQLite concurrency/migration execution and Docker smoke tests were not run because the connected repository interface does not provide a Python checkout/runtime. No runtime pass count is claimed.
- Security/recovery invariant: a stale relay worker cannot terminally acknowledge a reclaimed event. Audit delivery remains at-least-once and requires an idempotent downstream consumer. This fencing does not make arbitrary external MCP operations exactly-once and must never be used to retry those operations.
- Current public SDK check (2026-12-29): official Python MCP SDK v2.4.1 remains latest stable, published 2026-12-21. SDK v2 is the current stable line; v1 remains maintenance-only. v2 supports Python 3.11+, stdio, Streamable HTTP, SSE and OAuth client APIs. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed.
- Remaining risks: outbox still is not wired into MCPInvocationGate; no supervised relay worker, downstream idempotent sink, retention/dead-letter inspection or crash/concurrency runtime suite exists. No GitHub MCP server credentials/configuration are assumed.
- Next: add an explicit outbox-backed audit sink and supervised relay interface, then integrate with invocation operation IDs while preserving fail-closed pre-dispatch authorization and never retrying external side effects.


## Quality-gate record — 2026-12-30 (strict audit lease expiry)

- Re-inspected the active branch and the previous lease-fencing implementation. Found a narrower race left by token fencing alone: after a lease expires but before another worker reclaims it, the original worker still holds the current token and could acknowledge the expired lease.
- Updated the atomic terminal transition to require `lease_until > now` in addition to event ID, dispatched state and exact lease token. At the expiry boundary the old worker is rejected; a later claim rotates the token and can complete normally.
- Added regression `test_expired_lease_cannot_finish_before_another_worker_reclaims_it` covering expiry-before-reclaim, re-claim with a different token, and successful completion by the new owner.
- Alternatives: rely only on lease token (insufficient until another claim); reclaim synchronously during finish (adds hidden state mutation and lock coupling); enforce token plus strict unexpired lease in the single conditional UPDATE (selected).
- Changed paths: `agent-platform/agent_platform/mcp/audit_outbox.py`, `agent-platform/tests/test_mcp_audit_outbox.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: source `07ba677ab52c99cf1e17d04e07f95b3c41efd162`; tests `67222cd396b90c21eb6e0d57fdd35415e591e0da`; matrix and status updates follow.
- Verification: GitHub writes and read-back only. No local checkout/runtime was exposed; pytest, Ruff, mypy, concurrency/migration execution and Docker smoke tests were not run. No runtime pass count is claimed.
- Current MCP security lookup (2026-12-30): CSA's 2026-09-30 analysis describes GHSA-qx49-fqc8-xw99, an OAuth issuer-validation flaw affecting MCP Python SDK 1.9.1–1.29.1 and 2.0.0–2.1.1, fixed in 1.30.0 and 2.2.0 respectively. The product's v1.30.1 pin is above the stated 1.x fix; no OAuth lifecycle is implemented, so do not add OAuth support by relying on implicit server metadata. Require explicit expected-issuer binding and targeted redirect/discovery tests before enabling it. Source: https://labs.cloudsecurityalliance.org/research/csa-research-note-mcp-python-sdk-oauth-flaw-20260930-csa-sty/.
- SDK comparison: official Python SDK repository/docs currently identify v2 as current stable; v2 documentation describes stdio, Streamable HTTP, SSE and OAuth client support. Current public release check confirms v2.4.1 from 2026-12-21; this run does not upgrade the product from v1.30.1 because transport and OAuth migration tests remain absent. Sources: https://github.com/modelcontextprotocol/python-sdk and https://py.sdk.modelcontextprotocol.io/.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task success, token, latency or cost improvement claimed.
- Remaining risks: the outbox is still not integrated into the invocation gate; no supervised relay worker, idempotent downstream consumer, crash/restart test or runtime concurrency suite exists. A lease expiry cannot stop a worker already in an external delivery call; downstream deduplication by stable event ID remains required.
- Next: wire the durable outbox into the audit sink using stable operation/event IDs, then add supervised relay recovery, duplicate-delivery tests and a real Python quality-gate run. Do not add hosted CI or modify curriculum/prototype directories.


## Quality-gate record — 2026-12-30 (bounded untrusted MCP JSON decoding)

- Re-inspected the latest feature branch, MCP stateless Streamable HTTP transport, its test suite, SDK dependency pin and implementation matrix. The custom stateless transport already bounded response bytes, but parsed JSON/SSE payloads with the standard decoder without a pre-decode structural nesting bound. A bounded byte string can still be adversarially nested.
- Added `_bounded_json_loads` to scan JSON structure before object construction, enforce a maximum nesting depth of 64 by default, ignore delimiters inside escaped strings, normalize invalid UTF-8, and convert decoder recursion failures into a controlled validation error. Applied it to JSON responses and both SSE parsing paths.
- Added regressions for deeply nested JSON values, escaped quotes/brackets in strings, and invalid UTF-8. Added a transport-level mock response regression proving excessive nesting is rejected before the JSON-RPC result is accepted.
- Alternatives considered: (1) rely only on the 1 MiB response-byte cap (insufficient structural bound); (2) decode first then recursively inspect (too late to protect decoder allocation/recursion); (3) lexical depth preflight then standard JSON decoder (selected; small and protocol-neutral). The scanner is intentionally not a JSON validator; the standard decoder remains authoritative for syntax.
- Changed paths: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: `1407aee7c0c1e87804a3eb725a2f5f0acd8a8b6e` (decoder), `469b000f26b93f0f3a82861b600006e958b64adc` (escape handling), `f7a9feabd01c75210eb9c2c05b6fcf6d1c6f33bd` (regression tests), `2f39c5bdc868bc88af7cf6d4360d02fb8eb48954` (simplified escaped-string test), `a20da2ac064c7ab3178e1164e0d85da766bd3bfd` (UTF-8 normalization), `a1ad6978af7c7bd3855245da0108cb90b131ec36` (invalid UTF-8 regression), `78594333f6e12f293c3da2445f381545b7fbf8be` (matrix).
- Current public MCP SDK check (2026-12-30): official Python SDK release page shows v2.4.1 as the current 2.x release, dated Dec 21, 2026. SDK v2.4.1 documents bounded JSON decoding, bounded log formatting and updated onboarding. SDK v2.2.0 also tightened OAuth issuer validation on every discovery path and same-origin redirect behavior; advisory GHSA-qx49-fqc8-xw99 lists fixes v1.30.0 and v2.2.0. Our maintained SDK v1 pin is 1.30.1, so it is above that OAuth fix, but remains on the v1 maintenance line. Do not bump to v2.4.1 as a version-only change: v2 is a breaking SDK/API and protocol-era migration. Keep v1.30.1 until a separate compatibility migration proves stdio/HTTP client, auth, pagination, cancellation and tool-call behavior against the new API. Sources: https://github.com/modelcontextprotocol/python-sdk/releases ; https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-qx49-fqc8-xw99 ; https://py.sdk.modelcontextprotocol.io/v2/.
- Verification: GitHub source writes and read-backs only. Python tests, Ruff, mypy, security scans, SDK runtime contract tests and Docker smoke tests were not run in this connected environment. No runtime pass count is claimed.
- Benchmark impact: no general coding or Linux kernel benchmark run; no task success, latency, token or cost improvement claimed. This adds a negative-path protocol robustness regression only.
- Remaining risks: no actual local test execution; JSON preflight max depth is 64 (configurable only at helper level, not public config); current SDK v1 pin needs a planned v2 migration; the scanner deliberately delegates full JSON syntax validation to the decoder.
- Next milestone: execute the focused stateless HTTP suite in a real checkout, then add equivalent malformed/deep SSE event coverage and a compatibility test matrix for SDK v1.30.1 versus v2.4.1 before changing the dependency.


## 2026-12-30 — Configurable stateless MCP JSON depth

- Added `StatelessHTTPConfig.max_json_depth` (default 64; valid range 1–256) and applied it consistently to JSON and SSE response decoding.
- Added invalid-configuration cases and JSON/SSE transport regressions for a configured depth limit of 4. Corrected the SSE fixture to use real LF event delimiters.
- Changed: `agent-platform/agent_platform/mcp/stateless_http.py`, `agent-platform/tests/test_mcp_stateless_http.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: implementation `94e616c17dd738f21e9a06093f0d53b4035df492`; tests `321fc1bda0397ca5f2146d77c1953d8393171b24`; SSE fixture correction `c00aeafc0474fdc1d1176aac0041f58ce097d73c`.
- Design choice: retain a conservative default, allow bounded operator tuning, reject unbounded/invalid values. One shared setting governs both response encodings to avoid a JSON/SSE policy split.
- Verification: GitHub reads/writes/read-back and branch comparison only. pytest, Ruff, mypy and Docker smoke tests were not executed; no runtime pass count claimed.
- Current public SDK check (2026-12-30): official MCP Python SDK v2.4.1, released 2026-12-21, is the latest v2 release. v2 is the current stable line, requires Python 3.11+, and v1 is maintenance-only. Product remains pinned to v1.30.1 pending migration contract tests. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: none measured; no coding or Linux kernel benchmark executed.
- Remaining risks: runtime tests and Docker smoke checks remain pending; full two-server MCP acceptance, OAuth migration and audit outbox/invocation integration remain incomplete. No GitHub MCP credentials are assumed configured.
- Next: execute focused stateless HTTP tests in a real checkout, then continue durable audit integration and provider capability contract testing. No hosted CI; curriculum and workflow-platform prototype unchanged; no production-readiness claim.


## 2026-12-30 — Audit relay lease-clock correctness

- Re-inspected the current relay, outbox and relay tests. Found that the test-only `run_once(now=...)` parameter synthesized the acknowledgement timestamp as `claim_time + lease - 1ms`. A slow delivery could therefore be acknowledged as valid even after the real lease had expired. This was an unsafe clock seam, not merely a flaky test.
- Removed caller-supplied time from the relay API. Claim and finish now both use the outbox's authoritative clock. Deterministic tests patch the outbox clock at its boundary rather than supplying an artificial acknowledgement time.
- Tightened numeric configuration validation to reject booleans, non-finite values and wrong types.
- Changed: `agent-platform/agent_platform/mcp/audit_relay.py`, `agent-platform/tests/test_mcp_audit_relay.py`.
- Commits: relay fix `bd30ae1d57db3ffd57ebfec8fb9c3d43fd4034c7`; clock-controlled tests `1b3a4babe4aa3a868a07aa973a10be511fe508d6`.
- Verification: GitHub source read, two focused updates and subsequent read-back are available. Runtime pytest, Ruff, mypy and Docker smoke tests were not run; no runtime pass count is claimed.
- Design alternatives: retain synthetic relay timestamps (rejected: can bypass lease expiry); use wall-clock sleeps in tests (rejected: slow/flaky); inject a clock into the outbox boundary (selected: deterministic while preserving one authoritative timestamp source).
- Benchmark impact: none measured. No general coding or Linux kernel benchmark was run.
- Remaining risks: downstream consumer must deduplicate event_id; relay is not yet composed into MCPInvocationGate or application lifespan; process-crash and consumer-commit/ack-loss integration tests remain pending.
- Next: add a regression in which the consumer runs beyond lease expiry and prove the stale acknowledgement is rejected, then wire the relay into application lifespan behind explicit dependency injection. No hosted CI; curriculum and workflow-platform prototype unchanged; no production-readiness claim.


## Quality-gate record — 2026-12-30 (audit relay timeout recovery)

- Re-inspected the relay, SQLite outbox, application composition and current implementation matrix before selecting this slice. The relay already had bounded delivery and lease fencing, but had no explicit regression for a consumer that hangs until asyncio.wait_for times out.
- Added tests/test_mcp_audit_relay_failures.py: verifies timeout cancellation, no acknowledgement on timeout, lease-expiry recovery with the same audit event ID, and rejects NaN/infinite timing configuration. The recovery assertion makes the boundary explicit: retry redelivers only the audit envelope; the relay has no callback capable of re-running the represented external operation.
- Changed paths: agent-platform/tests/test_mcp_audit_relay_failures.py.
- GitHub commit: 97a3839b3519782f599f1f551559c78ff7cfdeb8.
- Verification: created the file on the existing development branch and read it back from GitHub. Python/pytest/Ruff/mypy/Docker execution remains unavailable in this connected GitHub environment; no runtime pass count is claimed.
- Design alternatives considered: (1) retry the whole operation (rejected: duplicate external side effects); (2) mark timeout as completed (rejected: audit loss); (3) leave the audit event leased and retry only the same event ID after expiry (selected). If a consumer accepted the event but its acknowledgement was lost, duplicate audit delivery remains possible; consumers must deduplicate by event ID.
- Public SDK check (2026-12-30): official MCP Python SDK v2.4.1 is latest, released 2026-12-21; v2 is the current stable line, requires Python 3.11+, and v1 is maintenance-only. Product remains on v1.30.1 pending a dedicated migration and compatibility test run. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: no model or coding benchmark run; no success-rate, latency, token or cost improvement claimed.
- Next: wire relay startup/shutdown into the application lifespan with an explicit consumer interface and test the full approval-gate → outbox → relay path, including process restart and consumer deduplication.


## Quality-gate record — 2026-12-30 (durable MCP audit sink and app relay lifecycle)

- Re-inspected the active branch's SQLite outbox, lease-fenced relay, invocation gate, FastAPI composition and prior timeout/recovery tests. The outbox and relay existed but no application-owned durable audit callback or lifecycle-managed relay connected them.
- Added `SQLiteAuditSink`: validates a narrow allowlisted event schema, rejects unexpected/credential-like fields, assigns event and relay-operation IDs, and persists the envelope to the shared SQLite outbox using `asyncio.to_thread` so synchronous SQLite work does not block the event loop.
- FastAPI `create_app` now creates the shared outbox and sink, exposes `app.state.mcp_audit_outbox` and `app.state.mcp_audit_sink`, and optionally starts an injected consumer's relay during lifespan. Shutdown cancels and awaits the relay before closing MCP connections. With no consumer configured, events remain durably queued and no implicit consumer is invented.
- Added tests for persisted envelope shape, rejection of extra/secret-bearing fields and non-string values, relay delivery without operation replay, and app lifecycle startup/drain/shutdown.
- Alternatives: (1) leave relay as a standalone helper (rejected: no app lifecycle); (2) silently consume events with a no-op consumer (rejected: false delivery guarantee); (3) expose a durable sink and require an explicitly injected consumer to activate relay (selected). The app does not silently instantiate an MCP invocation gate because authentication and grant policy remain host-owned.
- Changed paths: `agent-platform/agent_platform/mcp/audit_sink.py`, `agent-platform/agent_platform/web/app.py`, `agent-platform/tests/test_mcp_audit_sink.py`, `agent-platform/tests/test_web_app.py`, `agent-platform/IMPLEMENTATION-MATRIX.md`, `agent-platform/STATUS.md`.
- Commits: sink `732cc22961a3e0159e9ba7af6adcaf99516b6631`; app composition `7ff9c7900c585189486687366fde4ed7d6d056fe`; sink tests `2562f4e7011119b540b5fb779ceb285275ab1154`; off-event-loop persistence `83d07d9657180148ef5f690c0cf1aaa6e1106dfa`; app lifecycle regression `000925b819dc6498b20f324cccef649296bba8f4`; unused import cleanup `0637900f84d2c2db098b0f939189647515cf90d3`; matrix `eabe2345b3f1279582f7919948c8cce110f7154a`.
- Verification: GitHub source writes and read-backs only. No Python checkout/runtime was exposed, so pytest, Ruff, mypy, compileall, SQLite crash/concurrency tests and Docker smoke tests were not run. No runtime pass count is claimed.
- Security/recovery invariant: the sink only persists audit envelopes; the relay consumer has no access to an operation executor. Delivery is at-least-once and consumer idempotency by event_id remains mandatory. Pre-dispatch writes still require the invocation gate's mandatory audit sink. The embedding host must explicitly pass `app.state.mcp_audit_sink` to `MCPInvocationGate`; the app factory does not create identity or grant policy.
- Current public MCP SDK check (2026-12-30): official Python SDK v2.4.1 remains latest, released 2026-12-21; SDK v2 is stable and v1 is maintenance-only. Production adapter remains v1.30.1 pending a real migration/compatibility suite. Sources: https://github.com/modelcontextprotocol/python-sdk/releases and https://py.sdk.modelcontextprotocol.io/get-started/installation/.
- Benchmark impact: none measured; no general coding or Linux kernel benchmark run.
- Remaining risks: runtime tests remain unexecuted; invocation-gate construction is still host-owned; the sink currently assigns a distinct operation_id per audit callback (the outbox event_id is the delivery deduplication key), and an embedding consumer must persist deduplication atomically with its own handling. No official GitHub MCP credentials are configured or assumed.
- Next: bind stable invocation correlation IDs to audit callbacks, then add a consumer-side SQLite deduplication example and execute the full focused test suite in a real checkout. Keep the curriculum and workflow-platform prototype unchanged; no hosted CI or production-readiness claim.


## Quality-gate record — 2026-12-30 (completion audit worker cancellation)

- Inspected the latest repository commits and current MCP invocation/audit implementation before changing code. The completion path already preserved a successful remote result when the audit sink raised an ordinary exception, preventing a retry of a completed external side effect.
- Found an uncovered adjacent failure: if the completion-audit coroutine itself raises `asyncio.CancelledError` (for example during supervisor shutdown), `audit_task.result()` propagated cancellation after the remote operation had already succeeded. That could still make the caller believe the operation failed and trigger an unsafe retry.
- Updated `MCPInvocationGate._record_completion` to treat cancellation of the audit worker as an audit-availability warning while preserving the successful remote result. Caller-requested cancellation remains separately deferred and propagated after audit completion.
- Added `test_completed_write_result_survives_completion_audit_worker_cancellation`: asserts warning, successful result, exactly one transport call and rejection of approval-ticket replay.
- Design alternatives: propagate worker cancellation (unsafe retry ambiguity); silently suppress it (hides audit loss); preserve the completed result and emit an explicit warning (selected). The warning is not durable telemetry; a future supervised outbox reconciliation mechanism is still required.
- Changed paths: `agent-platform/agent_platform/mcp/invocation.py`, `agent-platform/tests/test_mcp_invocation.py`, `agent-platform/STATUS.md`.
- Commits: implementation `b5ad498442db96122534d0e88922de89496485d6`; regression test `98abd9f19cdf2851fe5550050def0cdfa12b191f`.
- Verification: GitHub source reads/writes and read-back only. Python/pytest/Ruff/mypy/Docker runtime checks were not available; no runtime pass count is claimed.
- Failure cases considered: ordinary audit sink exception, audit worker cancellation, caller cancellation, duplicate retry after successful remote write, and one-time approval replay.
- Benchmark impact: no general coding or Linux kernel benchmark executed; no task-success, token, latency or cost improvement claimed.
- Next milestone: add a durable reconciliation path for an authorized operation whose completion event could not be persisted, without re-dispatching the external tool. Then execute the focused invocation/audit suite in a real Python checkout.

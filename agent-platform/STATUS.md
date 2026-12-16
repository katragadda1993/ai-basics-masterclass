## Quality-gate record — 2026-12-16 (GitHub-shaped write approval integration)

- Re-inspected the latest repository state, current GitHub-shaped stdio fixture, production MCP host, policy evaluator, durable SQLite approval ledger and existing host unit tests. The previous integration exercised read-only GitHub-shaped tools at the SDK boundary, while approval tests used only an in-memory fake transport; no test crossed both the real stdio subprocess and the production approval gate.
- Added `tests/test_mcp_github_write_approval.py`. It launches the credential-free GitHub-shaped MCP subprocess, discovers and validates its catalog, and routes `create_issue` through `MCPHost` backed by `SQLiteApprovalStore`. It asserts: no grant is denied without dispatch; a local write grant creates a pending approval without dispatch; explicit approval dispatches exactly once; and replay cannot dispatch again.
- Alternatives: test only the policy evaluator (already covered, but misses SDK/process integration); connect to a live GitHub account (rejected: credentials/network and real side effects); exercise the real local MCP subprocess through the durable host gate (selected).
- Security/recovery: fixture has no credentials/network and its issue creation is in-memory only. The approval ticket remains bound to server/tool/arguments/catalog fingerprint and is consumed atomically before dispatch. A remote timeout remains ambiguous and is not automatically retried. This test does not establish authenticated human identity or a browser approval endpoint.
- Verification: GitHub accepted the test and status update; both were read back. This connector session has no local Python checkout/runtime, so pytest, Ruff, mypy, install, and smoke tests were NOT run. No automated pass is claimed.
- Benchmark impact: no model/task benchmark executed; this adds an executable integration acceptance case for approval-gated writes.
- Remaining risks: the approval issuer/approver API is still not bound to authenticated operator identity with CSRF protection; browser-facing consequential invocation remains disabled. Runtime test execution, malformed output, cancellation, pagination and remote OAuth/Streamable HTTP authorization remain outstanding.
- Next: implement authenticated operator session + CSRF-protected review endpoints and a redacted durable inbox, or keep all consequential invocation unreachable from the browser until that boundary is complete. Preserve deny-by-default grants.
- No hosted CI added. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

## Quality-gate record — 2026-12-16 (GitHub-shaped MCP second-server fixture)

- Re-inspected the current stdio integration test, production SDK connection boundary, product status and current MCP authorization/transport guidance. The existing credential-free fixture covered local tool/resource/prompt discovery, but there was no second server contract fixture for GitHub-shaped repository operations.
- Added `tests/fixtures/mock_github_mcp_server.py`, an isolated official-SDK stdio fixture exposing repository metadata, issue listing and a create-issue write-shaped tool. Added `tests/test_mcp_github_contract_fixture.py` to launch it through the same production `MCPConnection`, discover all three tools and exercise the two read-only operations.
- Alternatives: depend on a live GitHub account (rejected: credentials, permissions and network make tests non-reproducible); only mock Python transport objects (rejected: misses stdio framing/process launch); add a second official-SDK child-process fixture with GitHub-shaped schemas (selected).
- Commits: fixture `440f5d3d1ba91f14239d036d509a5367ac884fb7`; integration test `5203c8ccd9bdd0de4d9bfe3d8d1381f9caa6f360`.
- Verification: GitHub accepted both writes. The fixture and test have not been executed: this connector environment has no local Python runtime/checkout. Pytest, Ruff, mypy, package install and smoke tests were NOT run; no pass is claimed.
- Security boundary: fixture is local-only and has no credentials/network access. Its `create_issue` tool is only a schema/discovery fixture; this test does not invoke it, classify it in the host policy layer, or prove approval gating. It is not the official GitHub MCP server and does not configure GitHub access.
- Benchmark impact: none measured. This adds reproducible integration coverage for a second server contract, not model/task benchmark results.
- Remaining risks: the two fixture tests are not yet run together; denied write/approval gating, malformed output, pagination, disconnect during call, reconnect after crash, cancellation, secret redaction, catalog invalidation, authenticated operator sessions and CSRF remain open or separately unverified. Consequential browser invocation remains disabled.
- Next: run both stdio fixture tests from a clean install, then add host-layer write denial/approval tests against the GitHub-shaped fixture and malformed-output/disconnect cases. Preserve the official GitHub integration guide; credentials must be user-configured.
- No hosted CI added/enabled. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

## Quality-gate record — 2026-12-16 (approval timestamp integer overflow)

- Re-inspected the current approval-review validator and regression tests after the previous Boolean timestamp fix. The exact-type guard correctly excludes booleans, but `math.isfinite()` converts arbitrary-size Python integers to float and can raise an uncaught `OverflowError`. A syntactically valid, very large integer timestamp could therefore escape the validator's documented error type.
- Changed finiteness checking to apply only to exact `float` values; integers are finite by definition and their computed lifetime is still constrained to a positive maximum of 15 minutes. JSON detachment now also normalizes serialization `OverflowError` and `RecursionError` into `ApprovalReviewValidationError`.
- Added regression tests for 10**400 timestamps in both timestamp fields. Existing Boolean and detached-record tests remain.
- Commits: implementation correction `814d424406dcce7054c0328ad5482f3684c809a8`; regression tests `2c597363b4d171940d270e23388026504d6d8946`. An initial implementation commit `978cd9ebcacc6c95c7240dcf80d8816b0854afab` was immediately corrected after read-back revealed escaped regex literals; authoritative source is the follow-up commit. Final read-back confirms original control-character and secret patterns are preserved.
- Alternatives: catch OverflowError around each finiteness check (rejected: unnecessarily treats valid integers as float-convertible); cap timestamp magnitude without a domain requirement (rejected: arbitrary policy); exact float finiteness plus integer lifetime bound (selected).
- Verification: source and test files were fetched again from GitHub; regexes, code and regression cases were inspected. Python/pytest/Ruff/mypy and application smoke tests were NOT run because this session has no local checkout/runtime. No automated pass is claimed.
- Security/recovery: malformed JSON serialization and extreme numeric metadata now fail with the validator's stable exception; no coercion or truncation occurs. This does not change approval authority, dispatch, or the outstanding authenticated inbox/CSRF blocker.
- Benchmark impact: none measured; this is a trust-boundary correctness fix, not a coding-agent benchmark result.
- Next: continue the authenticated operator-session/CSRF and durable redacted approval inbox work; keep browser-facing consequential invocation disabled until those gates and runtime tests pass.
- No hosted CI added. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

## Quality-gate record — 2026-12-16 (approval review timestamp type integrity)

- Re-inspected the approval-review validator, JSON Schema, approval-store timestamp checks and existing regression tests. The SQLite ledger already rejects booleans explicitly because Python treats `bool` as an `int`; the redacted approval-review validator relied on later JSON Schema validation instead of enforcing the same boundary invariant directly.
- Added an explicit exact-type check for `created_at` and `expires_at` before schema validation. Added `tests/test_mcp_approval_review.py` covering both boolean values in both timestamp fields and a valid detached-record case.
- Alternatives: rely on JSON Schema's current boolean/number distinction (rejected: leaves the trust-boundary invariant implicit); coerce booleans to floats (rejected: silently changes malformed input); exact numeric type guard (selected).
- Commits: validator `2b1d49cc40168dca03f3a65f0af37b189422b94f`; tests `90b4e16a346a0415389148f71d01910321e23668`.
- Verification: validator, test and status files were read back from GitHub after their commits. Python/pytest/Ruff/mypy and app smoke tests were not run because this session has no local checkout/runtime. No test pass is claimed.
- Security/recovery: rejects malformed display metadata before persistence/rendering; no bearer ticket or raw arguments are added to the record. Does not implement operator identity, CSRF, durable inbox listing, or approval dispatch.
- Benchmark impact: none measured; this is approval metadata validation, not a coding-agent benchmark result.
- Next: implement authenticated operator session + CSRF + durable redacted inbox while keeping browser-facing consequential invocation disabled.
- No hosted CI added. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

## Quality-gate record — 2026-12-16 (real stdio MCP lifecycle fixture)

- Re-inspected the current official-SDK adapter, its configuration guards and existing mocked pagination/cancellation tests. The adapter had no credential-free test crossing the actual subprocess transport boundary.
- Added `tests/fixtures/stdio_mcp_server.py`, a minimal official SDK v2 server exposing one deterministic `echo` tool. Added an integration test that launches it through the production `MCPConnection` stdio path, discovers the tool, invokes it, exits, then repeats with a fresh connection to exercise reconnect.
- Alternatives: continue using mocked client objects (rejected: does not exercise framing/process lifecycle); invoke an external third-party MCP server (rejected: non-deterministic and credential/network dependent); launch a repository-owned SDK fixture as a child process (selected).
- Commits: fixture `0ac4e2ae675a2a077c7515ed0b29b5f4201d1ae4`; integration test `1d58a649b634d904c9fb5112e938ac310af25889`.
- Verification: fixture and test changes were committed. This session has no local checkout/runtime, so pytest, Ruff, mypy and an actual subprocess launch were NOT run. The test is not claimed as passing; GitHub read-back is pending final verification.
- Failure considerations: each lifecycle uses a fresh process/client; test has a 15-second adapter deadline; it does not yet test abrupt server death mid-call, cancellation of an in-flight subprocess tool, or remote Streamable HTTP.
- Benchmark impact: none measured. This improves MCP transport integration coverage, not coding-agent model/task performance.
- Next: verify committed fixture/test contents, then add abrupt-disconnect and in-flight cancellation cases and run the focused integration test in a local checkout. Continue two-server acceptance work with a mocked GitHub-compatible contract; no credentials are assumed.
- No hosted CI added. Curriculum and workflow-platform prototype untouched. No production-readiness claim.

## Quality-gate record — 2026-12-16 (stdio executable target validation)

- Re-inspected the current MCP SDK adapter and its transport security tests. The stdio command allowlist canonicalized paths but did not verify that an allowed path was an executable regular file; a directory or non-executable file could pass configuration validation and fail only at process launch.
- Tightened the adapter to require an existing regular file with execute permission before allowlist acceptance and before constructing SDK subprocess parameters. Added negative tests for a directory and a non-executable file.
- Alternatives: rely on subprocess launch errors (rejected: late, less actionable failure); validate only the allowlist string (insufficient); validate canonical target type and execute permission at configuration time (selected).
- Verification: source/test changes committed and read back from GitHub. Python tests, Ruff, mypy and runtime subprocess smoke tests were not run because this connector session has no local checkout/runtime. No test pass is claimed.
- Security limits: filesystem permissions can change between validation and process creation; OS sandboxing and an explicit executable allowlist remain required. This does not add network or filesystem isolation.
- Benchmark impact: none measured. This reduces misconfiguration and unsafe launch ambiguity; no coding-agent benchmark was run.
- Next: add a real credential-free stdio mock-server lifecycle test (start, discover, call, disconnect, reconnect) and then run the two-server MCP acceptance suite locally.
- No hosted CI added. Curriculum and workflow-platform prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-16 (deterministic provider profile identity)

- Re-inspected the model capability contract, Ollama metadata mapper, protocol normalizer tests, provider diagnostic schema, benchmark definitions and MCP approval/security status. The fixed general and Linux kernel/driver task specifications already exist; no executable benchmark runner or baseline is present.
- Added a deterministic SHA-256 fingerprint to each credential-free `ModelCapabilities` record. Canonical sorted JSON makes the value independent of mapping insertion order while any evidence/limit change invalidates the fingerprint. Added regression coverage for stable ordering, changed capability data and digest length; documented its scope and limits.
- Commits verified: `a49cd9cc02f293b1423aee6a6103a07634b03252` (implementation), `d6602f0d3903637d27c566d8f40c7246285f3cf6` (tests), `323a9ed55c91a2da493fafb03c4c3afbceb745e9` (contract documentation).
- Alternatives: cache on raw JSON serialization (rejected: mapping order creates false misses); use provider/model names alone (rejected: misses feature/limit changes); hash canonical credential-free capability data (selected). A profile hash is not a runtime conformance certificate and must be combined with adapter/model version and endpoint identity in a future cache key.
- Verification: inspected source/test/doc changes and confirmed each GitHub commit SHA. **No Python runtime is available through this connector session**, so pytest, Ruff, mypy, package install, security scan, local-only egress test and app smoke test were NOT RUN. No test pass is claimed.
- Benchmark impact: none measured; this improves deterministic profile identity/cache invalidation only. No model comparison or task benchmark was executed.
- Security/recovery review: credentials and endpoint auth are absent from the hashed object; unknown remains distinct from unsupported. A stale endpoint/model version could still reuse a profile if a future caller keys only on this hash. Tool invocation must remain separately gated by fresh catalog generation, schema validation, grants and one-time approval; ambiguous remote writes must not be replayed.
- Remaining risks: active per-provider protocol probes and runtime tool-call/streaming contract execution are pending; trace emission is not wired into task execution; authenticated approval inbox/CSRF and durable redacted review records remain a blocker to browser invocation. The two-server GitHub + local mock MCP acceptance suite, coding sandbox, VS Code extension and benchmark runner are still incomplete. GitHub MCP credentials/server are not configured.
- Next milestone: add a deterministic mocked provider capability-probe runner and trace emission at the provider boundary, then execute the contract suite from a clean checkout. Continue authenticated approval-inbox remediation before enabling consequential invocation.
- No hosted CI added/enabled. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

## Quality-gate record — 2026-12-16 (current MCP specification adoption review)

- Re-inspected the product README, MCP host, approval ledger, host tests, durable approval-store tests, declarative registry tests and benchmark plan. Existing host behavior revalidates schema and catalog generation after approval consumption; durable tickets use wall-clock expiry while the in-memory development ledger uses monotonic time. The application still exposes no browser-facing tool invocation route.
- Reviewed the official MCP `2026-07-28` specification, changelog, versioning guidance and release announcement. The current revision is stateless at the protocol layer, moves protocol version/client capability declarations into request metadata, removes the old initialize/session assumptions for the modern era, and formalizes list caching and extensions.
- Added `docs/MCP_2026_SPEC_ADOPTION.md` and linked it from the product README. It defines the 2026-07-28 and 2025-11-25 compatibility targets, SDK boundary, cache invalidation, deprecation handling, failure/recovery behavior and explicit verification gates. No claim of current-protocol runtime conformance is made.
- Alternatives: newest-only pinning (rejected because legacy servers remain deployed); hand-rolled negotiation/transports (rejected due protocol/security drift); official SDK negotiation plus independent local policy (retained).
- Repository writes verified: documentation commit `c2a70a48afb7e689770b80a1757b60bb9978b25b`; README commit `ab0247ce9b7fd439e3395511b16491b70187f60a`.
- Quality gates: remote source/doc inspection and GitHub write confirmation only. Pytest, Ruff, mypy, package install, protocol conformance, dependency/security scans, benchmark runner and app smoke tests were **NOT RUN**; no local checkout or Python runtime is available through this repository connector. No test pass claimed.
- Benchmark impact: none measured. This is a compatibility specification update, not a model/task performance result.
- Remaining risks: exact SDK version/lockfile and modern Streamable HTTP runtime behavior have not been verified; the two-server GitHub + mock MCP acceptance suite is incomplete; authenticated approval inbox, OAuth, task worker, coding sandbox, VS Code extension and runnable benchmark remain incomplete. No GitHub MCP server or credentials are configured.
- Next milestone: add a deterministic local SDK protocol contract suite for modern stateless HTTP and legacy handshake peers, run it from a clean checkout, then continue authenticated approval inbox remediation. Keep consequential invocation disabled until identity, CSRF and durable redacted approval records are verified.
- No hosted CI added/enabled. Curriculum and `workflow-platform/` prototype untouched. No release or production-readiness claim.

## Quality-gate record — 2026-12-15 (approval display secret-pattern coverage)

- Re-inspected the approval-review validator, schema, tests, ledger and ADR-0005.
- Extended display-field detection for common GitHub token prefixes, GitLab tokens, AWS access-key identifiers, common `sk-` strings and PEM private-key headers. This is defense-in-depth, not a general secret scanner.
- Added regression cases for those formats. Existing lifetime, finite timestamp and detached-record checks remain unchanged.
- Commits: `dd9f02286f15234b08593dfd51bedffdb0843ba1` (validator), `5e31605ab2d8d7d9870c295057ef6f2e4140c72d` (tests).
- Alternatives: model-generated summaries (rejected); generic secret-scanner coupling (rejected); focused display-field patterns plus trusted typed summary construction (selected).
- Verification: source/test inspection and GitHub commit confirmation only. Pytest, Ruff, mypy, packaging, security scans and runtime smoke tests were not run because no local checkout/runtime is available. No test pass claimed.
- Benchmark impact: none measured.
- Remaining risks: arbitrary, encoded and novel secrets evade regex detection. Authenticated operator sessions, CSRF, durable redacted records and dispatch-time digest/catalog revalidation remain gated by ADR-0005. No GitHub MCP server or credentials configured.
- Next: authenticated local operator session and CSRF-protected approval inbox; execute provider and MCP contract suites when a local runtime is available.
- No hosted CI changes; curriculum and prototype untouched; no production-readiness claim.

## Quality-gate record — 2026-12-15 (approval inbox threat-model gate)

- Re-inspected the live API, MCP settings UI, host, SQLite approval ledger, Ollama capability profile/tests and both fixed benchmark specifications. The capability metadata probe and the versioned general/kernel task suites already exist; there is still no executable benchmark runner or measured baseline.
- Added `docs/adr/0005-approval-inbox-identity.md`. This is a concrete security design decision: loopback is not human identity; the existing opaque ticket is a bearer capability and SQLite stores only its hash/digest, not a safe review summary. Therefore no browser approval/invocation route should be exposed yet.
- Compared four approaches: loopback-only approval endpoint (rejected), persistence-only inbox (rejected), authenticated session + CSRF + durable redacted review record (selected), native CLI-only approval (interim fallback, not sufficient for requested web UX).
- Security cases explicitly covered in the ADR: local-process spoofing, cross-origin/CSRF, replay/expiry, catalog/schema change, concurrent reviewers, secret-bearing arguments, malicious descriptions, malformed output and ambiguous remote timeout.
- Commit: `754f56aa71a45a5b862136186d974d4db19c24fd` (ADR only).
- Quality gates: inspected source and benchmark specs through GitHub connector; verified the new file write by returned commit SHA. Python tests, Ruff, mypy, security/dependency scans, protocol conformance and smoke tests were **not run**; no local checkout/runtime is available in this session. No automated pass is claimed.
- Benchmark impact: none measured. Fixed task definitions and pinned kernel snapshot were inspected; no seeded fixtures, validators, runner or baseline scores were added.
- Remaining risks: browser approval identity/CSRF, durable displayable approval records, approval/audit UI, provider runtime contract tests, MCP two-server acceptance run, executable benchmark runner, coding sandbox, VS Code extension and other workflows remain incomplete. No GitHub MCP server/credentials are configured.
- Next milestone: implement local operator bootstrap/session and CSRF protection plus a durable redacted approval-record schema; keep consequential invocation disabled until concurrent/replay/secret-redaction tests pass. In parallel, add the provider contract-test runner and seeded benchmark fixtures.
- No hosted CI added/enabled. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

# Product status

## Quality-gate record — 2026-12-15 (MCP protocol compatibility and approval boundary)

- Re-inspected the live MCP manager, host, catalog, manager tests, product status and SDK dependency range. The application already uses the official Python MCP SDK 2.x; current official documentation confirms SDK v2 supports both the 2026-07-28 modern stateless protocol and legacy 2025-11-25 handshake clients through automatic discovery/fallback.
- Added `docs/MCP_PROTOCOL_COMPATIBILITY.md` describing protocol-era behavior, stdio/Streamable HTTP transport selection, untrusted-server invariants, current acceptance gaps and test plan.
- Added ADR-0004 recording the decision to use SDK negotiation rather than pinning a single era or reimplementing protocol transport, and to keep browser-facing invocation/approval decisions disabled until authenticated operator identity and CSRF protections exist.
- Commits: `bf6cc11c0d7ca4cf6d9ce608f160d0f294159eea` (compatibility guide), `6592c503cb52afecb97629f3c2e3fdfe864c9416` (ADR).
- Public documentation reviewed on 2026-12-15: https://blog.modelcontextprotocol.io/posts/2026-07-28/ and https://py.sdk.modelcontextprotocol.io/whats-new/. The spec's modern era changes discovery, per-request metadata and Streamable HTTP routing; legacy clients remain a compatibility requirement.
- Design alternatives: newest-version-only pinning (rejected: excludes existing servers); hand-rolled negotiation/transports (rejected: duplicates security-sensitive SDK behavior); official SDK 2.x automatic negotiation plus independent local policy (selected); hardcoded single-provider integration (rejected: violates user-managed MCP requirement).
- Quality gates: repository source/docs inspection and GitHub write/read confirmation only. Python tests, protocol conformance tests, Ruff, mypy, dependency/security scans and application smoke tests were **not run** because this connector-only session has no local checkout/runtime. No automated pass is claimed.
- Benchmark impact: none measured; this is compatibility and security-boundary documentation, not a task-success or token-cost result.
- Remaining risks: effective grants are still supplied to the host boundary rather than managed through an authenticated approval inbox; no browser invocation route should be enabled until identity, CSRF and auditable grant ownership are implemented. OAuth UX, two-server runtime acceptance, live GitHub MCP connection, reconnect/cancellation failure injection, coding runner, VS Code extension and benchmark execution remain incomplete. No GitHub MCP credentials/server configured.
- No hosted CI added or changed; no curriculum or prototype folder modified; no production-readiness claim.
- Next milestone: implement a read-only, bounded approval inbox that exposes no secrets, then add authenticated decision handling and regression tests before enabling any consequential MCP invocation endpoint.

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
- Change committed: exact numeric type membership (`type(value) in (int, float)`) is now required for issue expiry and approve/reject/consume clock values, preserving finite-number checks.
- Regression tests committed: boolean expiry rejection before database writes; boolean clock rejection for approve, reject and consume (both boolean values).
- Commits: `3728db3170f153e6214e73b1da05a24b3a1d2bff` (implementation), `50e9a48ffb8be3ca0ee7048a1df0c412aa710e20` (tests).
- Runtime pytest, Ruff, mypy, dependency/security scans and application smoke tests: **not run**. Repository connector access does not provide a local checkout or Python execution runtime. No test pass or release-readiness claim.
- Alternatives: timestamp coercion was rejected because it preserves boolean ambiguity; `isinstance` was rejected because it accepts booleans; exact int/float types plus finite checks were selected.
- Invalid values fail before a transaction or ticket mutation. Clock skew and ambiguous remote-write outcomes after timeout remain unresolved; consumed tickets must not be retried automatically.
- Benchmark impact: none measured; this hardens approval input validation and does not affect model task scores.
- Next: run approval-store, binding and concurrency tests from a clean checkout, then the full local quality gate. Continue authenticated approval decisions and durable audit; do not expose approval-decision HTTP routes before identity and CSRF controls are implemented.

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


## Quality-gate record — 2026-12-11 (catalog resource bounds)

- Repository inspected: MCP catalog accepted arbitrarily large tool lists and descriptions before copying and caching untrusted server metadata.
- Change committed: catalog constructor now accepts positive resource budgets (defaults: 512 tools, 4 MB aggregate canonical metadata, 256 KB per tool, 16,000 description characters). Updates reject over-budget metadata before replacing the existing snapshot.
- Regression tests added: tool-count limit, description limit, per-tool byte limit, aggregate byte limit, positive configuration, and preservation of the previous valid snapshot after a rejected update.
- GitHub commits: `744bfb4893fefe1cac99e72df67c60f13524e4d1` (implementation), `94bab2f3a61e4d6258e79553f4076fd03536b862` (tests).
- Runtime pytest, lint, type checks, security scan and smoke test: not run; this automation environment has repository connector access but no checked-out runtime.
- Benchmark impact: not measured. This change bounds worst-case catalog memory/context pressure; task success and token savings have not been benchmarked.
- Residual risk: JSON Schema validation itself can still be CPU-intensive for deeply nested schemas within the byte budget. Add a schema-depth/complexity budget if adversarial fixtures demonstrate a practical issue; do not infer safety solely from byte size.
- No external MCP server was started and no credentials were accessed.


## Quality-gate record — 2026-12-11 (schema complexity bounds)

- Repository inspected: catalog byte and count budgets did not bound JSON Schema nesting depth or node count before validation; deeply nested schemas could cause excessive recursion/work.
- Change committed: CatalogCache now enforces configurable schema limits (32 nested levels and 10,000 nodes by default) using iterative traversal before canonicalization and JSON Schema validation. Cyclic in-memory structures are rejected explicitly.
- Regression tests committed: deep schema, wide schema and cyclic schema rejection.
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; connector-only repository access in this session.
- Benchmark impact: not measured. This bounds pre-validation traversal work; no task-success or token-efficiency improvement is claimed.
- Residual risk: the JSON Schema implementation still has its own validation costs within the bounded schema size. Fuzzing and dependency-version-specific tests remain necessary. MCP payloads arrive as JSON, so cyclic structures are not representable on the wire; the explicit check hardens internal callers.
- No external server or credentials used; no hosted CI configuration changed.
- Design alternatives: (1) byte budget only, (2) iterative depth/node preflight plus existing schema validation (selected), (3) a separate schema-validation worker with OS resource limits (deferred until profiling justifies operational complexity).

## Quality-gate record — 2026-12-11 (schema graph correctness)

- Repository inspected: schema complexity preflight used a global visited-object set. This rejected valid in-memory JSON-like schemas that reused the same child object in multiple branches, even though no cycle existed.
- Change committed: iterative depth-first traversal now tracks the active ancestor chain and removes nodes on exit. True back-edges are rejected; shared subtrees are traversed and accepted. Node/depth budgets still bound total traversal work.
- Regression test committed: shared property schema reused under two sibling keys is accepted; existing cycle-rejection regression remains.
- Commits: `9cb490918d7d567c37a7c1903d202ab93cd9c751` (fix), `322c00d7ca3655622c0bd638dd4bb170c2b72677` (test).
- Runtime pytest, lint, type checks, security scan and smoke test: not run; repository connector access only.
- Benchmark impact: not measured. This fixes a correctness false-positive without changing the configured resource budgets.
- Residual risk: schema validation cost within the accepted depth/node/byte bounds still depends on the pinned JSON Schema implementation; fuzz and runtime tests remain required.
- No external MCP server or credentials used; no hosted CI configuration changed.

### Alternatives reviewed

1. Global visited set: simple but incorrectly conflates DAG sharing with cycles.
2. Active-ancestry iterative DFS (selected): accurately detects cycles, preserves stack safety, and has bounded traversal.
3. Deep-copy/canonicalize first: still risks recursion or CPU costs and adds memory pressure; not selected.

## Quality-gate record — 2026-12-11 (catalog determinism and isolation)

- Added regression tests proving tool-order-independent catalog fingerprints and stable name ordering.
- Added task-scoped selection test proving callers receive defensive copies and cannot mutate cached schemas.
- Added per-server invalidation test proving invalidating one connection leaves other server catalogs intact.
- Commit: `715268f86cbd22231a75a4c78319531ef5103e71`.
- Runtime pytest, lint, type checks, security scan and smoke test: not run; this session has repository connector access only.
- Benchmark impact: not measured. These tests lock down deterministic cache behavior and prevent cross-server invalidation regressions; no token or latency savings are claimed.
- Residual risk: cache is process-local and is not yet bound to live MCP server lifecycle notifications. The UI registry remains configuration-only.
- No credentials or external MCP servers used; no hosted CI configuration changed.

### Alternatives reviewed

1. Inject every connected tool schema into every model request: simple but wastes context and increases exposure to untrusted metadata.
2. Select explicit task-scoped tool names from a per-server deterministic cache (current direction): lower context overhead and clearer audit scope.
3. Build a semantic retrieval/ranking layer over all tool descriptions: potentially convenient, but adds prompt-injection and ranking failure modes before the basic lifecycle is integrated. Defer until benchmark data supports it.


## Quality-gate record — 2026-12-11 (MCP argument snapshot isolation)

- Security review found a time-of-check/time-of-use gap: MCPHost.invoke validated and approval-hashed a caller-owned mutable dictionary, then awaited approval consumption before passing that same dictionary to the transport. A concurrent caller could mutate nested arguments during the await, causing dispatch to differ from the approved request.
- Change committed: invocation now requires a dictionary, serializes and parses it as strict JSON before policy/schema validation, approval digest creation and dispatch. The transport receives only this stable snapshot; non-JSON values and NaN/Infinity are rejected before dispatch.
- Regression tests committed: mutate caller arguments while approval consumption is blocked and verify the transport receives the originally approved snapshot; reject non-JSON values before transport.
- Commits: 43844e117e2bfa6caa24f8a9b1de41951511168d (implementation), 2918d46593f0930a8c30d2645b6445b61d99d8ad (tests).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; this environment has repository connector access only.
- Benchmark impact: not measured. This is a correctness/security fix; no throughput or token improvement is claimed.
- Residual risk: this snapshot prevents caller mutation after the JSON snapshot is made. It does not provide network-side idempotency for remote writes; timeout ambiguity still requires state inspection and fresh approval. The approval-store contract remains synchronous and should stay short/non-blocking.
- No credentials, external MCP servers or hosted CI configuration were changed.

### Alternatives reviewed

1. Trust callers not to mutate dictionaries: rejected; a public async API cannot safely rely on that convention.
2. Deep-copy arbitrary Python objects: rejected; custom objects and non-JSON values create ambiguous serialization and validation semantics.
3. Strict JSON round-trip snapshot before validation (selected): creates the exact data shape sent over MCP, rejects non-JSON values and binds approval to dispatched arguments.


## Quality-gate record — 2026-12-11 (GitHub MCP operator documentation)

- Inspected the current MCP registry, manager, SDK adapter, settings API/UI, status matrix and setup instructions before documenting integration.
- Added `docs/integrations/github-mcp.md` with the official `ghcr.io/github/github-mcp-server` stdio/Docker profile, host environment-variable reference pattern, absolute executable allowlisting, least-privilege recommendations, independent verification and credential rotation guidance.
- Explicitly documented current limitations: settings are declarative only; no connection test or live discovery UI; no HTTP authorization-header/OAuth flow; configured tool names are not effective grants; GitHub credentials are not configured by this commit.
- Design alternatives: remote OAuth (not yet supported by the product HTTP adapter), local stdio with environment reference (documented current path), and direct native GitHub integration (rejected because it would bypass the MCP-first connector boundary).
- Quality gates: repository file inspection and documentation cross-check performed; Python tests, lint, type checks, secret scan and live MCP handshake not run. No GitHub token was read or used.
- Benchmark impact: none; documentation-only change.
- Remaining risk: Docker access is a powerful host capability and requires a trusted operator; the environment reference is not an OS keychain. The current registry/API/UI still does not start or connect the profile.
- No hosted CI configuration changed; no production-readiness claim.



## Quality-gate record — 2026-12-11 (stdio lifecycle regression coverage)

- Inspected the existing official-SDK adapter and credential-free stdio fixture.
- Added a reconnect regression: open the local fixture, invoke a deterministic tool, close the context, then create a fresh connection and invoke it again. This tests the documented reconnect contract rather than attempting to reuse a closed SDK session.
- Existing deadline regression remains in the same test module and asserts that a deliberately slow fixture tool raises `TimeoutError` at the configured client deadline.
- Commit: `23773b0f55c6dff4d6daf27cba90009e73214a38`.
- Verification: GitHub API confirmed the file update and commit. Tests were not executed because this session has repository connector access but no checked-out Python runtime. No pass result is claimed.
- Benchmark impact: none measured; this is lifecycle regression coverage, not a performance result.
- Remaining risks: client-side timeout does not guarantee remote execution stopped; the fixture's sleep may continue until the child process is shut down. Reconnect is a new process/session, not transparent in-place session recovery. The complete two-server acceptance suite, OAuth, live GitHub discovery, cancellation propagation and catalog invalidation against server notifications remain unverified/planned.
- No credentials accessed, no external side effects, and no hosted CI changes.

### Alternatives reviewed

1. Reuse a closed SDK client: rejected because transport/session state is no longer valid.
2. Recreate a fresh connection per reconnect (tested contract): selected; makes initialization and capability discovery explicit.
3. Add an always-on supervisor with exponential restart: deferred until lifecycle manager and durable task semantics exist; premature supervision could duplicate ambiguous writes.


## Quality-gate record — 2026-12-11 (aggregate MCP discovery budget)

- Repository inspected: the SDK adapter bounded page count but appended every item returned by each page without an aggregate item ceiling. A server could return very large pages and consume unbounded memory despite the page limit.
- Change committed: added a configurable aggregate listing ceiling (default 10,000 items; accepted configuration 1–100,000) and reject a page before appending when it would exceed the remaining budget. This applies to tools, resources, resource templates and prompts through the shared paginator.
- Regression tests committed: aggregate overflow across pages is rejected; a result exactly at the configured limit is accepted; invalid limits are rejected.
- Commits: `e2c18fb9a415d5cfb9d6bd1bb93b40a23b7d525c` (implementation), `185732a2fcba81897504f9f2366e805d7c5be4b0` (tests).
- Runtime pytest, Ruff, mypy, dependency/security scan and application smoke test: not run; this session has repository connector access but no checked-out runtime. GitHub API verified the two commits and file updates only.
- Benchmark impact: not measured. The change bounds the number of retained discovery objects; memory/latency measurements and compatibility tests against real MCP servers remain outstanding.
- Residual risk: an individual server response page is decoded by the SDK before the adapter checks its item count. Transport response-byte limits and server-side page sizing are still needed to bound peak memory for a single oversized response.
- No credentials or external MCP servers used. No hosted CI changes. No production-readiness claim.

### Alternatives reviewed

1. Page-count limit only: insufficient because one page may contain arbitrarily many items.
2. Aggregate item budget in the shared paginator (selected): consistent across tools/resources/templates/prompts and rejects before retaining an over-budget page.
3. Separate streaming iterator with backpressure: potentially lower peak memory, but would change the current list-returning API and all discovery callers; defer until a real consumer needs streaming.


## Quality-gate record — 2026-12-11 (MCP discovery end-to-end deadline)

- Repository inspected: paginated MCP discovery applied the full timeout independently to every page. With a configured 30-second timeout and 100-page cap, a slow server could keep one logical listing alive far longer than 30 seconds.
- Change committed: `_list_all` now wraps the complete pagination loop in one `asyncio.timeout` deadline. The item/page caps and repeated-cursor checks remain in place.
- Regression test committed: two deliberately slow pages must hit the one-second overall deadline rather than receive one second each.
- Commits: `4b50561ce6c78a4ccc5599f98c5eee1765e610e4` (implementation), `fa34a29077097d869df730a4a10f0cb51a9794a1` (test), `47eaa1d85355a758d02d4d2788c32afa19ce2004` (transport docs).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; this run had GitHub repository access but no checked-out execution environment.
- Benchmark impact: not measured. This closes a bounded-latency defect; no throughput or token-efficiency improvement is claimed.
- Residual risk: SDK transport cleanup and remote-side cancellation semantics remain transport-dependent. A timeout cannot establish that a remote write did not complete; no automatic retry is permitted for ambiguous writes.
- No external MCP server or credentials used; no hosted CI configuration changed.

### Alternatives reviewed

1. Per-page timeout (previous behavior): simple but permits timeout multiplication by page count.
2. One end-to-end deadline (selected): matches caller expectations and bounds total operation duration.
3. Separate page and overall deadlines: offers tuning flexibility but adds configuration and confusing failure semantics without measured need.


## Quality-gate record — 2026-12-11 (stdio child environment injection)

- Security review found that environment-variable references were validated syntactically but not semantically. A profile could map a credential value into variables such as LD_PRELOAD, PYTHONPATH, NODE_OPTIONS or shell startup hooks, changing how the stdio child loads code before the MCP protocol starts.
- Change committed: registry validation now rejects dynamic-loader prefixes (LD_ and DYLD_) and a denylist of interpreter/runtime/shell injection variables. Ordinary application secret references remain supported.
- Regression tests committed for LD_PRELOAD, LD_LIBRARY_PATH, LD_AUDIT, DYLD_INSERT_LIBRARIES, PYTHONPATH, PYTHONHOME, NODE_OPTIONS, BASH_ENV, ENV and GCONV_PATH, plus acceptance of safe application credentials.
- Commits: 29dedd863f4657098dac02b3d659f6fbc55168b8 (implementation), 0c6f0c096ed2b729ee20a5baa7cbd778f0b23eb7 (tests), 492333d9a24afa327db288ffa313b804c383b3dd (security documentation).
- Verification: GitHub API confirmed each file update and commit. Runtime pytest, Ruff, mypy, dependency/security scan and application smoke test were not run because this execution has repository connector access but no checked-out runtime.
- Benchmark impact: none measured; this reduces a subprocess configuration attack surface and does not claim task throughput or token improvements.
- Residual risks: this denylist is not a subprocess sandbox and does not sanitize every possible environment interaction. Executable allowlisting, minimal parent environment, OS-level filesystem/network restrictions and a scoped credential broker remain necessary before enabling untrusted servers.
- No external server or credentials used; no hosted CI changes; no production-readiness claim.

### Alternatives reviewed

1. Permit all syntactically valid names: rejected because loader/runtime variables can alter child execution before MCP initialization.
2. Deny all environment entries: safest but prevents legitimate server authentication and configuration.
3. Deny runtime-loading and interpreter-startup controls while retaining application credential references (selected): a targeted defense-in-depth improvement; the OS sandbox and least-privilege environment remain required.


## Quality-gate record — 2026-12-11 (SDK direct-call environment boundary)

- Repository inspection found that the declarative MCP registry rejected dangerous runtime environment keys, but the lower-level SDK adapter accepted a directly constructed `MCPServerConfig`. That allowed callers bypassing the registry to pass variables such as `LD_PRELOAD`, `PYTHONPATH` or `NODE_OPTIONS` into a stdio child process.
- Change committed: the SDK adapter now independently rejects the same runtime-loader/interpreter/shell-startup variables and all `LD_*`/`DYLD_*` keys. The guard executes during connection configuration, before process launch.
- Regression tests committed: 14 direct-adapter negative cases, including dynamic-loader, interpreter, shell and environment-conversion keys. Existing safe application-variable test remains.
- Commits: `55e4725a2943472f56fc5e58a89a4b32fcf8d6c4` (implementation), `b302337a04ed13cff5024d3cc36a0d2afa94672f` (tests), `5cf39ddab5d09c46e9883f0f0a521b6e0a9da685` (transport docs).
- Quality gates: source and test diffs inspected through repository reads; pytest, Ruff, mypy, dependency/secret scans and runtime smoke test not run because this session has repository connector access but no checked-out execution environment.
- Benchmark impact: not measured. This closes a defense-in-depth bypass; no throughput or token reduction is claimed.
- Residual risk: environment allowlisting is not process sandboxing. A permitted executable can still access resources available to the application account. Use a separate OS identity/container, filesystem/network restrictions and explicit secret injection before connecting untrusted servers.
- Alternatives: registry-only validation (rejected because direct SDK callers bypass it); duplicate validation at the process boundary (selected, minimal and fail-closed); a single typed constructor that makes direct construction impossible (not practical for the current public adapter API).
- No credentials or external MCP servers used; no hosted CI configuration changed.


## Quality-gate record — 2026-12-11 (MCP subprocess environment resource bounds)

- Repository inspected: the SDK boundary rejected dangerous environment variable names and NUL values, but accepted arbitrarily many variables and arbitrarily large values. A trusted configuration error or compromised registry caller could therefore create oversized child-process environments and trigger launch failures or resource pressure.
- Change committed: SDK-level validation now requires a dictionary with string keys/values, at most 64 variables, at most 16 KiB per value, and at most 64 KiB aggregate UTF-8 key/value bytes. Limits are enforced before constructing stdio launch parameters.
- Regression tests committed: too many variables, oversized individual value, oversized aggregate mapping and non-string key rejection. Existing valid small environment mappings remain covered.
- Commits: `6cf8144cff1084e7fc946d46c098ed430289f4d7` (implementation), `23703661042736885a1e5a5050ad7cc212502c7c` (tests), `753469bfb9f36d137ae0ae51ab01a189a9aec626` (documentation).
- Verification: GitHub API accepted each file update and returned commit identifiers. Python tests, Ruff, mypy, dependency/security scans and application smoke test were not run because this run has repository connector access but no checked-out execution environment. No test-pass claim is made.
- Benchmark impact: not measured. This is a bounded-resource/security improvement; no token, latency or task-success gain is claimed.
- Remaining risks: limits do not make an untrusted executable safe; executable allowlisting and workspace scoping remain mandatory. A single UTF-8 encoding operation is bounded by the 16 KiB character precheck (UTF-8 bytes cannot be smaller than character count). OS-specific environment size ceilings can be lower than this product cap, so launch errors must remain visible and actionable.
- No credentials or external MCP servers used. No hosted CI configuration changed. No production-readiness claim.

### Alternatives reviewed

1. Rely on operating-system exec limits and surface subprocess errors: minimal code but inconsistent failure behavior and no product-level bound.
2. Bound count, each value and aggregate bytes at the SDK boundary (selected): predictable resource ceiling even when callers bypass the registry.
3. Replace arbitrary environment maps with named secret handles only: stronger secret management direction, but requires a vault/keychain resolver and UI lifecycle not yet implemented; pursue separately rather than conflating it with size validation.


## Quality-gate record — 2026-12-12 (UTF-8 environment byte accounting)

- Repository inspection found a boundary mismatch in the MCP stdio environment validator: the 16 KiB per-value budget was checked using Unicode character count, while the aggregate budget used UTF-8 bytes. A value containing multibyte characters could therefore exceed the documented byte budget.
- Implementation committed: compute UTF-8 encoded byte length once and enforce the per-value limit against that value.
- Regression tests committed: reject a three-byte UTF-8 value exceeding 16 KiB, and accept a multibyte value below the limit.
- GitHub commits: `befaca716f59813c218af1b9c2c6870868b3da51` (implementation), `0fb3fd0d9328c589c6ffbea6b1905946544751d1` (tests).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; this session has repository connector access but no checked-out Python runtime.
- Benchmark impact: not measured. The change closes a resource-limit bypass; it is not evidence of improved task success or token efficiency.
- Residual risk: aggregate accounting is a byte budget over key plus value content, not the exact serialized environment block size imposed by every operating system. OS-specific process limits still apply.
- No MCP server was launched and no credentials were accessed.

### Design alternatives

1. Character-count limits: rejected because Unicode makes character count diverge from encoded process-environment size.
2. UTF-8 byte limits at the adapter boundary: selected; deterministic and aligned with the existing aggregate accounting.
3. Platform-specific native environment-block estimation: deferred until supported OS targets and their actual process APIs are defined.

### Next milestone

Run the MCP acceptance suite in a checked-out environment, then integrate the existing SDK adapter with the server registry and durable audit/approval layer. Do not claim live GitHub MCP integration until an actual server is configured and exercised.


## Quality-gate record — 2026-12-12 (approval capability binding)

- Repository inspected: approval tickets were bound to server/tool/arguments, but not to the catalog fingerprint or locally assigned risk classification. If an MCP server changed a tool definition while a ticket was pending, the ticket could otherwise authorize the changed definition with the same name and arguments.
- Change committed: the approval digest now includes the stable catalog fingerprint and local risk level as well as the exact request digest. Existing one-time, expiry, and atomic-consumption semantics are unchanged.
- Regression tests added: a catalog description/schema metadata change invalidates an outstanding approval; escalation from WRITE to CONSEQUENTIAL cannot reuse a WRITE approval.
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; repository connector access only, without a checked-out runtime.
- Benchmark impact: not measured. This is a security correctness fix; no throughput or token savings are claimed.
- Residual risk: approval tickets are still not bound to a complete versioned policy/grant identifier. Current invocation re-evaluates the current grant and fails closed for missing/disabled permissions; a future policy-version mechanism should bind team/tenant policy changes explicitly if multi-user support is introduced.
- No external MCP server or credentials used; no hosted CI configuration changed.

### Alternatives reviewed

1. Bind only arguments: insufficient when server capability metadata changes.
2. Bind arguments + catalog fingerprint + local risk (selected): small deterministic extension with no schema migration.
3. Persist a full policy snapshot/version in every approval record: stronger governance for multi-user policy administration, but premature before tenant-scoped policy exists.

## Quality-gate record — 2026-12-12 (approval expiry boundary regressions)

- Re-inspected the SQLite approval ledger and its existing regression suite. The implementation invalidates tickets when `expires_at <= now` and consumes a ticket even when the supplied request digest does not match. These are important security invariants that were not separately asserted at the exact boundary.
- Added two regression tests: a ticket is invalid and pruned at the exact expiry instant; a digest-mismatch attempt burns the ticket so it cannot subsequently be replayed with the originally approved digest.
- Commit: `64e17ab48fe8a6787dd6394360cebe64c6a64350` (tests only).
- Verification: GitHub accepted the update. The file was fetched before editing and the returned commit SHA confirms the write. Python tests, Ruff, mypy, dependency/secret scans and application smoke tests were not executable in this repository-connector-only run; no runtime pass is claimed.
- Benchmark impact: not measured; this adds security regression coverage and makes no performance claim.
- Alternatives considered: (1) leave boundary semantics implicit in SQL comparison — rejected because an off-by-one regression could silently extend approval validity; (2) assert exact expiry and digest-mismatch burn — selected as two focused, deterministic invariants; (3) add a new expiry-state migration — unnecessary because existing schema already records expiry timestamps.
- Remaining risks: the full MCP acceptance suite and actual runtime remain unverified. The digest-mismatch burn is intentionally fail-closed and can deny recovery from a caller mistake; a fresh approval is required.
- No credentials, external MCP servers, or external side effects were used. No hosted CI configuration was changed. No production-readiness claim.


## Quality-gate record — 2026-12-12 (approval ledger input validation)

- Repository inspected: SQLite approval-store methods are public persistence boundaries. Although the MCP host supplies a fixed positive pending-ticket limit and finite timestamps, direct callers could pass a boolean/non-integer/non-positive limit or NaN/infinite timestamps. SQLite accepts floating-point NaN/Infinity in ways that make expiry ordering and enforcement difficult to reason about.
- Implementation committed: `SQLiteApprovalStore.issue` now rejects empty ticket/digest values, non-positive or non-integer limits (including bool), and non-finite expiry timestamps. `consume` rejects empty identifiers/digests and non-finite current timestamps before opening a transaction.
- Regression tests committed: invalid limits (0, -1, True, fractional) leave the ledger empty; NaN and positive/negative infinity are rejected for issue and consume.
- Commits: `c5be4f83512a4de48f49e66df78b7a2eef0380af` (implementation), `fc1dfa09f63570e444204ffb0836df10b3bf4b96` (tests).
- Verification: GitHub accepted both file updates. Runtime pytest, Ruff, mypy, security scans and application smoke test were not run because this execution has repository connector access but no checked-out runtime. No test-pass claim is made.
- Benchmark impact: not measured; this hardens the persistence boundary and does not claim token, latency or task-success gains.
- Alternatives reviewed: (1) trust the host's current caller validation — rejected because the store is independently callable; (2) validate at the SQLite store boundary — selected, preserving schema/API and failing before transaction; (3) add SQL CHECK constraints and migration — deferred because API validation closes the immediate invalid-input path without migration, while database constraints may be appropriate for future schema versioning.
- Residual risks: the ledger is local single-user state and does not implement tenant policy versions; timestamps still rely on wall-clock time across processes. OS directory ownership and platform-specific file protections remain operator responsibilities. No external MCP server or credentials were used; no hosted CI changes; no production-readiness claim.

## Quality-gate record — 2026-12-12 (approval/catalog refresh race)

- Repository inspected: `MCPHost.invoke` bound approval to the catalog fingerprint captured before awaiting approval consumption, but did not re-check that fingerprint afterwards. A concurrent catalog refresh during a slow durable-store operation could therefore leave a stale approval eligible for dispatch.
- Change committed: after consuming an approval, the host re-reads the catalog, rejects dispatch if the snapshot is missing or its fingerprint changed, and validates the stable argument snapshot again against the current schema.
- Regression test committed: a deterministic fake approval store changes the catalog during `consume`; the host must return `REQUIRE_APPROVAL` and the transport must receive zero calls.
- Commits: `777fd56cd70a19c0ddab43e5b0a5df00639b83fe` (implementation), `d671a3af4a79c0e1f1620e1b88be46e99790f5f2` (regression test).
- Runtime pytest, lint, type checks, security scan and smoke test: not run; this run has repository connector access but no checked-out Python runtime.
- Benchmark impact: not measured. This is a fail-closed race-condition fix; no throughput or token-efficiency improvement is claimed.
- Residual risk: the re-check narrows the approval-await race but does not make catalog refresh and transport dispatch one atomic operation. A refresh can still occur after the final re-check; a future lifecycle manager should serialize per-server catalog mutation and dispatch or use a generation lease held through dispatch. Remote timeout ambiguity still forbids automatic replay.
- No external MCP server or account credentials used; no hosted CI configuration changed.

### Alternatives reviewed

1. Ignore refreshes after approval issuance: rejected because the tool's capability definition can change before dispatch.
2. Re-check fingerprint and schema immediately after approval consumption (selected as the smallest safe incremental fix).
3. Add a per-server read/write lock held from final validation through dispatch: stronger atomicity, but requires lifecycle-wide lock ownership and cancellation-safe lock semantics; defer until the registry and live connection manager are integrated.


## Architecture decision — 2026-12-12 (catalog generation/dispatch serialization)

- Added ADR-0004 defining the required per-server async generation gate for the future lifecycle manager. It explicitly records that the recent post-approval fingerprint recheck is an incremental mitigation, not atomic serialization: catalog refresh can still race after the final check and before/during transport dispatch.
- Decision compares post-check-only, per-server async gate, and global lock. Per-server gate is selected because it isolates unrelated integrations and gives lifecycle code one mutation/dispatch coordination boundary.
- Required cancellation, disconnect, concurrency, generation-change and ambiguous-write tests are enumerated in the ADR. Do not claim the race fully closed until all catalog mutation paths use the gate and those tests pass.
- Commit: `b31da39725cd53d5d4c62ee4cb3c8bd2bb7a7ac0` (ADR).
- Verification: ADR created and GitHub returned commit SHA. No source behavior changed. Python tests, lint, type checks, security scans and smoke test not run; no local checkout/runtime is available in this session.
- Benchmark impact: none; architecture decision only. No performance or reliability improvement is claimed before implementation and tests.
- Remaining risks: lifecycle manager is not wired; current catalog methods remain independently mutable. No GitHub MCP server or credentials were configured, no external side effects occurred, and hosted CI remains unchanged.


## Quality-gate record — 2026-12-12 (lifecycle lock scope audit)

- Inspected the live `MCPManager`, `CatalogCache` and `MCPHost` implementations after ADR-0004.
- Found that manager per-server locks currently serialize only `start()` and `stop()`; catalog updates/invalidation and host invocation do not acquire them. Therefore they do not close the documented catalog-refresh/dispatch race.
- Updated ADR-0004 to explicitly distinguish existing lifecycle serialization from the still-unimplemented generation gate and to require a single guarded catalog/invocation ownership boundary.
- No source behavior changed. No tests, lint, type checks, security scan or smoke tests were run; this was a repository-only inspection.
- Benchmark impact: none measured. This is an accuracy/security-governance clarification, not a reliability fix.
- Remaining risk: the race remains open until all catalog mutation and dispatch paths share the same per-server gate. Direct CatalogCache mutation must not remain available to untrusted application call sites after integration.
- Alternatives: (1) assume current start/stop locks cover the gate — rejected; (2) add a lock only in MCPHost — insufficient while catalog mutation bypasses it; (3) make the manager own both catalog mutation and invocation, or inject one shared gate everywhere — required direction.
- No credentials or external MCP servers used; no hosted CI changes; no production-readiness claim.


## Quality-gate record — 2026-12-12 (managed MCP generation lease)

- Implemented in MCPManager: the per-server lifecycle lock now covers startup catalog publication, explicit catalog refresh, managed invocation (approval and transport completion), and catalog invalidation after successful stop.
- Added bind_invocation(catalog, host), requiring the host to use the exact catalog instance, plus manager-owned refresh_catalog() and invoke() entry points. Different server IDs use independent locks; disconnected invocation fails closed.
- Regression tests added: active dispatch blocks refresh until completion; stop invalidates the catalog; disconnected invocation is rejected.
- Commits: 3c3a50cd4435c8d33c4a0926c0249f53cef77ba6 (implementation), f05a22a782aa121341cff8a29fd057a363e67284 (tests), b1a374e2ad613d83e314b4fe80c8179b2762c71f (canonical server identity).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; connector-only environment, no checked-out Python runtime.
- Benchmark impact: unmeasured. Same-server refresh/stop intentionally waits behind a long-running invocation.
- Residual risk: CatalogCache.update/invalidate remain public synchronous methods, so direct callers can bypass the manager lease. All live call sites must route through the manager; encapsulation is still required before claiming race closure. A hung transport can delay refresh/stop. Cancellation releases the asyncio lock but does not prove the remote server stopped processing.
- No external MCP server or credentials used; no hosted CI changes.

Alternatives: a global lock was rejected because it blocks unrelated servers; a per-server manager lease was implemented as the smallest composable change; converting synchronous CatalogCache methods to async locking was deferred. The concurrency regression is committed but unexecuted.


## Quality-gate record — 2026-12-12 (MCP generation-lease failure paths)

- Re-inspected the current manager, catalog, manager tests and product status before continuing. The manager holds a per-server lock through approval and transport dispatch; cancellation of an asyncio waiter should release only that waiter's acquisition attempt, not corrupt the lock.
- Added two focused regression tests: a blocked invocation on one server does not block a second server's catalog refresh; cancelling a refresh task while it waits behind an active invocation does not poison the lock and a later refresh succeeds.
- Commit: `4b96e2300c3742d5484a58d26a2e80a524cc0e64` (tests only).
- Verification: GitHub accepted the file update. Tests, Ruff, mypy, security scans and application smoke tests were not run because this run has repository connector access but no checked-out Python runtime. No runtime pass is claimed.
- Benchmark impact: not measured. These are concurrency regression tests, not evidence of improved task success, latency or token efficiency.
- Alternatives reviewed: (1) global lock, rejected because it serializes unrelated servers; (2) one lock per server, retained; (3) async lock inside CatalogCache, deferred because it would require changing the synchronous cache API. Cancellation is tested at the waiting boundary; cancellation during a transport call remains transport-dependent and cannot prove a remote operation stopped.
- Remaining risks: public CatalogCache.update/invalidate methods can still be called outside MCPManager, so the generation guarantee depends on all live mutation call sites using the manager. The wider MCP acceptance suite and runtime remain unverified. No external MCP server or credentials were used, and no hosted CI was enabled.
- Next milestone: encapsulate catalog mutation behind a manager-owned interface, audit all call sites, then execute the complete MCP acceptance suite in a checked-out environment.

## Quality-gate record — 2026-12-12 (startup cancellation cleanup ownership)

- Repository inspection found a lifecycle gap: if startup failed or was cancelled and the compensating transport close also failed/cancelled, the manager swallowed the cleanup error and discarded the only connection handle. This could orphan a stdio child/session and made operator retry impossible.
- Change committed: startup failure now retains the connection handle and reports a sanitized error state whenever compensating cleanup fails. The existing explicit stop() path can retry cleanup; successful cleanup still leaves no registered connection.
- Regression test committed: cancel discovery, inject a second cancellation during compensating close, assert the handle remains owned, then retry stop() and assert the second close succeeds.
- Commits: 816106232de29cd1a44fef016e7989b90876eeb2 (manager fix), 00b63df7db00ccaab98c2d55df5d545d6e157178 (regression test).
- Verification: GitHub content updates succeeded. Python tests, Ruff, mypy, security scan and application smoke test were not run because this connector-only session has no checked-out runtime. No benchmark was run; reliability impact is a regression invariant, not a measured pass-rate improvement.
- Alternatives: (1) discard failed connection and rely on process exit (rejected: ownership is lost); (2) retain handle and require explicit cleanup retry (selected); (3) spawn a background reaper (deferred: adds hidden lifecycle activity and shutdown races).
- Residual risks: retrying a close may itself fail repeatedly; the operator must keep the manager alive and retry or terminate the parent process under a documented recovery procedure. A process crash still relies on OS child-process semantics. No remote server was connected and no credentials were used.
- No hosted CI settings were changed. No production-readiness claim.
- Test-fixture follow-up: the regression now explicitly injects a second cancellation while compensating close is blocked, so it reaches the intended failure branch instead of waiting indefinitely. Commit: 63040750cb5f5f36125d78d08cae46af6bfc1b7f.


## Quality-gate record — 2026-12-12 (fail-closed capability refresh)

- Re-inspected the manager, catalog and lifecycle tests. A failed capability refresh previously left the prior catalog and a connected status intact; managed invocation could therefore continue using stale schemas after the server's current capabilities became unknown.
- Changed refresh to use asyncio.TaskGroup, cancelling sibling discovery operations on failure. On any refresh failure or cancellation, the manager now invalidates that server's catalog, records a sanitized error state, and re-raises. Invocation requires both an owned connection and a healthy connected status. A successful explicit refresh restores the connected state and publishes a fresh catalog.
- Added a regression test for stale-catalog invalidation, blocked invocation, and recovery after a subsequent successful refresh.
- Commits: 04e616eb020b23c370af36d45c0d756b9cac3608 (fail-closed status and invocation guard), 0fc3da47ed54633d0ae6ab245359b6d3201f392a (TaskGroup sibling cancellation), 8d120a8461468da258482a741203f89e2e454881 (regression test).
- Verification: GitHub accepted all three file updates. Runtime pytest, Ruff, mypy, security checks and smoke tests were not run; this run has connector-only repository access and no checked-out Python runtime. No runtime pass is claimed.
- Benchmark impact: not measured. This is a fail-closed security/reliability invariant; no task-success or latency gain is claimed.
- Alternatives reviewed: (1) retain stale catalog and allow calls during refresh error — rejected; (2) invalidate only after successful refresh — rejected because it leaves stale authority usable; (3) invalidate and mark unhealthy on every failed refresh, then require explicit rediscovery before invocation — selected. TaskGroup was chosen over gather because a failed discovery must cancel sibling calls before the generation lease is released.
- Residual risks: direct callers can still mutate the public CatalogCache outside MCPManager; transport cancellation remains server-dependent; no live GitHub server or remote OAuth flow was exercised. A refresh can fail transiently and require operator retry, intentionally preferring fail-closed behavior over availability.
- No credentials accessed, no external side effects, and no hosted CI changes. No production-readiness claim.
- Next milestone: encapsulate catalog mutation, then run the complete credential-free mock MCP acceptance suite in a checked-out environment.


## Quality-gate record — 2026-12-12 (live MCP server revocation)

- Repository inspected: the manager checked the server registry at startup, but invocation trusted the in-memory connection state thereafter. Disabling a server in the registry did not immediately revoke new calls until the transport was stopped.
- Change committed: every invocation now re-reads the matching registry entry while holding that server's generation lease. Missing or disabled entries fail with `PermissionError` before host policy/transport dispatch. An already-running call is not retroactively cancelled; explicit stop remains responsible for transport cleanup.
- Regression test committed: start a server, disable its registry entry, verify a subsequent invocation is denied, then verify explicit stop closes the retained connection.
- Commits: `a748cabac84cee94ac5ccf88579b4d052ce5472a` (implementation), `a105ade877d6879c5ce2ef02a27adb9a3afead44` (test).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; this run has GitHub connector access but no checked-out runtime.
- Benchmark impact: not measured. This is a permission-revocation correctness improvement; no throughput or token savings are claimed.
- Residual risk: registry re-read is process-local to this manager's registry view; another process editing a shared registry file may still have filesystem/cache consistency considerations. An already-dispatched remote operation cannot be recalled by disabling the entry. Operators must stop the server to terminate the transport and inspect ambiguous remote writes before retrying.
- Three options reviewed: (1) only disable the UI toggle and wait for restart, rejected as delayed revocation; (2) re-read enabled state before dispatch under the per-server lease, selected; (3) asynchronously terminate the connection immediately on registry mutation, deferred because registry mutations currently have no manager event hook and cancellation semantics for in-flight remote writes need a separate contract.
- No external MCP server or credentials used. Hosted CI remains unchanged.


## Quality-gate record — 2026-12-12 (live MCP configuration identity)

- Repository inspected: invocation rechecked the server's enabled/registered state, but a connected session could continue using its old command, arguments, endpoint, environment-reference mapping, or tool allowlist after an operator edited the registry and left the server enabled.
- Change committed: the manager stores a SHA-256 fingerprint of the canonical serialized server configuration at successful startup. Every invocation compares the current registry entry against that fingerprint under the per-server lifecycle lease. A mismatch fails closed and requires explicit stop/restart; successful stop clears the fingerprint.
- Regression test committed: edit the live server arguments while connected, verify invocation is rejected, then explicitly stop/restart and verify the lifecycle recovers.
- Commits: `171c6887b464ba974947127b8896f4378bbb123a` (manager), `d66f45bd1de38a82ce361d5c0ec140f6fae86f5a4` (test).
- Verification: GitHub API confirmed both file updates and commit IDs. Pytest, Ruff, mypy, dependency/security scans and application smoke test were not run; no local runtime checkout is available in this session.
- Benchmark impact: not measured. This closes a configuration-staleness permission gap; no latency, throughput or token reduction is claimed.
- Residual risks: the fingerprint is process-memory state and is not a substitute for durable manager recovery; environment variable values can change without changing their reference names, so credential rotation should still stop/restart the affected connection. Already-dispatched remote operations cannot be recalled. The manager's per-process lock does not create a distributed lock across multiple application instances.
- No GitHub MCP credentials were accessed, no external MCP server was connected, and no hosted CI was added.

### Alternatives reviewed

1. Re-read only the enabled flag: insufficient because command/endpoint/allowlist edits leave the old connection active.
2. Compare the entire canonical config fingerprint on each dispatch (selected): deterministic, cheap, and catches all declarative changes without storing secret values.
3. Tear down connections through registry change events: useful for prompt cleanup, but event delivery across processes and crash recovery are additional moving parts. Keep invocation-time enforcement as the security boundary even if event-driven cleanup is added later.


## Quality-gate record — 2026-12-12 (MCP credential rotation)

- Repository inspected: live MCP configuration identity already included server settings and environment-variable reference names, but not the current values behind those references. Rotating a token in the host environment without changing its variable name could leave an established session authorized with the old credential.
- Change committed: the in-memory session fingerprint now includes SHA-256 digests of resolved environment-variable values. Plaintext credentials are neither stored in the fingerprint nor included in status output. A changed or missing referenced value changes the fingerprint and blocks new dispatch until the operator stops and restarts the session.
- Regression test committed: rotate the referenced secret after connection, assert invocation is denied, verify the rotated value is absent from status/fingerprint representations, then explicitly restart.
- Commits: `a36be66aa1f463964d1b03633c8dc66faddb01c2` (implementation), `030f307c03bfe4101d482851ea87e78573de6ec4` (test).
- Verification: GitHub API accepted both file updates. Runtime pytest, Ruff, mypy, security scan and smoke test were not run; this session has repository connector access but no checked-out runtime.
- Benchmark impact: not measured. This closes a credential-rotation authorization gap; no performance or token-efficiency improvement is claimed.
- Residual risks: environment values are sampled when the fingerprint is computed, not continuously watched. An environment change immediately after the check can race with dispatch; the running process's environment is normally stable, but an explicit secret-provider version/lease would provide stronger semantics. Hashes of low-entropy secrets can be guessed if exposed; fingerprints remain process-local and must never be logged or persisted. Remote OAuth token refresh is not implemented by this change.
- No external MCP server was started, no credentials were read beyond the configured environment reference during normal manager operation, no GitHub product integration was configured, and no hosted CI settings were changed.

### Alternatives reviewed

1. Fingerprint only the environment-variable reference name: low overhead but misses rotation under a stable name.
2. Include a digest of each resolved value in the in-memory fingerprint (selected): detects value changes without retaining plaintext; digest is never exposed through status/logging.
3. Introduce a secret-provider API with immutable version identifiers and revocation callbacks: stronger lifecycle semantics, but a larger interface change; defer until keychain/OAuth support is implemented.


## Quality-gate record — 2026-12-12 (credential fingerprint privacy)

- Re-inspected the live MCP manager and its credential-rotation regression. The prior implementation used an unkeyed SHA-256 digest of each resolved environment value inside the configuration fingerprint. Although plaintext was not retained, a low-entropy credential could be tested offline if an attacker obtained the fingerprint and knew the non-secret configuration.
- Implementation committed: resolved secret values now use HMAC-SHA-256 with a process-random 256-bit key before inclusion in the canonical configuration fingerprint. The key is neither persisted nor exposed. Restarting the process also restarts all live MCP sessions, so fingerprints need not survive restart.
- Regression test committed: verifies the fingerprint differs from the legacy construction using an unkeyed SHA-256 secret digest and contains no plaintext credential.
- Commits: `d603387b8374a06372706c4d2e0d47a036c206e0` (implementation), `d8010098793bf8a306169fdb82669fa5662ae5bd` (test).
- Verification: GitHub API confirmed both file updates and commit identifiers. Pytest, Ruff, mypy, dependency/security scans and application smoke tests were not run because this session has repository connector access but no checked-out Python runtime. No runtime pass is claimed.
- Benchmark impact: not measured; this reduces offline credential-guessing exposure if process memory/config fingerprints leak, with no task or token-efficiency claim.
- Alternatives: (1) retain unkeyed SHA-256 (deterministic but permits offline guesses); (2) process-random HMAC key (selected; minimal change and no persistent secret); (3) OS keychain-backed stable HMAC key (deferred until a cross-process fingerprint persistence requirement exists).
- Residual risks: process memory compromise can expose the HMAC key and resolved credential; this is not a secret vault or credential broker. Fingerprints are process-local by design. No MCP servers or external credentials were used, and no hosted CI settings changed.


## Quality-gate record — 2026-12-12 (MCP credential snapshot race)

- Re-inspected the manager, its regression suite, status record and package configuration. Found a time-of-check/time-of-use defect in the previous HMAC change: startup resolved environment values for the transport, then independently re-read them to calculate the stored fingerprint. A credential rotation between those operations could leave a connection using the old secret while recording the new secret's identity.
- Implementation committed: `_config_and_fingerprint()` resolves each referenced value once, derives its process-keyed HMAC digest from that exact value, and builds both the SDK transport configuration and canonical fingerprint from the same snapshot. Startup stores that returned fingerprint. Invocation still recomputes current identity and fails closed after rotation.
- Regression test committed: a fake connection rotates the environment value immediately after receiving its transport configuration; the test asserts the active session fingerprint remains tied to the credential actually supplied to the transport and therefore differs from the newly configured identity.
- Commits: `9484e6e1692cb4e49c8ca00c173860fceb30d791` (implementation), `a50d2b0cd8f15120f33023f8f59104a9287a9e32` (regression test).
- Verification: GitHub accepted both file updates. Tests, Ruff, mypy, dependency/security scans and smoke tests were not executed; this session has connector-only repository access and no checked-out Python runtime. No runtime pass is claimed.
- Benchmark impact: not measured. This closes a credential identity race; no throughput, task-success or token-efficiency improvement is claimed.
- Alternatives: (1) resolve secrets twice and rely on stable process environment (rejected: rotation race); (2) snapshot values once and derive transport config plus fingerprint from that snapshot (selected); (3) replace environment references with a versioned secret-provider lease (deferred; stronger revocation semantics but larger interface change).
- Residual risks: process-memory compromise can expose resolved credentials and the process HMAC key; the current design is not an OS keychain or secret broker. An already-running remote operation cannot be recalled after rotation. No external MCP server or credentials were connected, no hosted CI was enabled, and no production-readiness claim is made.
- Next milestone: execute the focused manager regression suite and full quality gate in a checked-out runtime, then close remaining catalog encapsulation and MCP integration gaps.


## Quality-gate record — 2026-12-12 (MCP startup configuration race)

- Repository inspected: the manager captured a consistent configuration/secret snapshot before creating a transport, but an operator could edit the registry or rotate an environment-backed credential while the asynchronous handshake and capability discovery were in progress. The manager could then publish a session that was already stale; dispatch would reject it later, but the stale process/session remained unnecessarily active.
- Change committed: immediately after handshake and capability discovery, recompute the current configuration identity and compare it with the exact startup snapshot. If it changed, fail startup and execute the existing compensating transport cleanup before publishing the connection or catalog.
- Regression test committed: a fake server mutates its registry configuration during tool discovery; startup must reject the stale session, close the transport and leave no published connection or fingerprint.
- Commits: `15c927506cf31df565d3f132b23cc8f84182a745` (implementation), `5e1d39e2e42b1c7e7007c3b4f46e0e4ef5cbc751` (regression test).
- Verification: GitHub API accepted both file updates. Runtime pytest, Ruff, mypy, dependency/security scans and application smoke test were not run; no checked-out execution environment is available in this session. No runtime pass is claimed.
- Benchmark impact: unmeasured. This avoids retaining a session that cannot safely dispatch; no task-success, latency or token-efficiency gain is claimed.
- Alternatives: (1) allow startup and rely on dispatch-time fingerprint rejection (safe from invocation but leaves stale resources); (2) revalidate immediately before publishing (selected; small change, uses the existing cleanup path); (3) continuously watch configuration and hot-restart transports (deferred until a supervised lifecycle and idempotent task semantics exist).
- Residual risks: a configuration can still change immediately after the final comparison; dispatch-time revalidation remains the authoritative gate. Cleanup can itself fail, in which case the manager intentionally retains ownership for a later stop retry. A remote side effect already initiated by a server cannot be rolled back by local cancellation.
- No external MCP server or credentials were connected. No hosted CI configuration changed. No production-readiness claim.


## Quality-gate record — 2026-12-12 (live registry startup revalidation)

- Re-inspected the previously committed startup race fix and found its post-handshake check fingerprinted the original immutable Pydantic config object again. That did not detect replacement, disablement or removal in the live registry while discovery awaited.
- Fixed startup to re-read the registry after discovery, require that the server still exists and remains enabled, and fingerprint the newly read config before publishing the connection/catalog.
- Added regression coverage for configuration replacement (existing test) plus disablement and removal during discovery.
- Commits: `8fdf3d9d0730a5c71f885bc63870039398c0d23a` (fix), `204326dd9c86c3d060f81541c6b292849175d391` (disable/remove tests).
- Verification: source/test changes and registry.remove API were inspected through GitHub; Python tests, Ruff, mypy, security scan and app smoke test were not executed because this session has no local checkout/runtime. The tests are committed, not represented as passing.
- Benchmark impact: not measured; correctness/security regression only.
- Residual risk: an operator can still mutate configuration immediately after the post-discovery read; invocation revalidates the live registry under the manager lease, so no tool dispatch is authorized against that stale identity. Automatic process termination/reconciliation after such a race remains future lifecycle-supervisor work.
- Alternatives: (1) recheck the original immutable object (incorrect), (2) re-read current registry and compare identity before publish (selected), (3) hold a cross-process registry read lock across network discovery (rejected because it blocks settings changes and risks long lock holds).
- No GitHub MCP credentials, external MCP servers, hosted CI or external side effects were used.


## Quality-gate record — 2026-12-12 (explicit MCP registry reconciliation)

- Repository inspected: the manager revalidated configuration on startup and invocation, but there was no explicit operation to converge existing sessions after registry edits. Disabling/removing a server prevented future invocation but could leave its process/session alive until an operator manually stopped it.
- Change committed: added `MCPManager.reconcile()`. It stops removed, disabled, configuration-changed, or secret-unresolvable sessions before starting enabled entries. A failed stop blocks replacement startup so two sessions cannot overlap under one server identity. Registry edits remain inert until this explicit lifecycle operation is called.
- Regression tests committed: disabled server cleanup, removed server cleanup, configuration replacement, missing rotated secret fail-closed behavior, and stop failure preventing replacement.
- Commits: `9e06756539029de746f6d9f73b1b910b99b3e88f` (manager), `df2e1c9f8296f55182e54181239696806105dbc9` (tests).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; this session had GitHub connector access but no checked-out execution environment.
- Benchmark impact: not measured. This closes a lifecycle/revocation gap; no latency, task-success or token-efficiency improvement is claimed.
- Residual risk: `reconcile()` is an explicit manager API and is not yet wired into the settings API/UI or a periodic supervisor. Operators must call it after registry edits. An unresponsive transport close can still block reconciliation according to the transport's shutdown behavior; bounded close deadlines are a follow-up.
- No external MCP servers or credentials were used; no GitHub account integration was configured; hosted CI remains unchanged.

### Alternatives reviewed

1. Stop sessions synchronously inside registry mutation: rejected because the registry is a durable configuration store and should not own network/process lifecycle.
2. Explicit reconciliation operation (selected): keeps config writes deterministic and lifecycle transitions observable, while enabling settings UI integration later.
3. Background polling supervisor: deferred until the application worker lifecycle and shutdown semantics are in place; adding a hidden polling loop now would make tests and shutdown less predictable.


- Follow-up review: reconciliation catches ordinary operational exceptions but deliberately propagates task cancellation. This prevents a cancelled settings/shutdown operation from being converted into a misleading aggregate failure or continuing to start other servers. Commit: `d228ec740f82f95b3e967c18f71cabd3684a1883`.


## Quality-gate record — 2026-12-12 (MCP reconciliation cancellation)

- Re-inspected the committed reconciliation implementation and its regression tests. Found that the startup loop caught `BaseException`, which also catches `asyncio.CancelledError`; a cancelled operator/shutdown operation could therefore be converted into an aggregate startup error and continue processing later entries.
- Changed the startup loop to aggregate ordinary `Exception` failures only. Cancellation now propagates immediately, consistent with the stop phase and the manager's invocation/shutdown semantics.
- Added a regression test asserting cancellation during reconciliation startup is propagated unchanged.
- Commits: `3555b79e62029c70a80d6b357dfc88c496505310` (implementation), `8dd27967354600667951c80c4d8578125d7bac47` (test), `54dab41b63b089c2d9bf0c36b430bd7a9c6c9f6b` (test import cleanup).
- Verification: source/test changes were pushed through the GitHub connector. Python runtime tests, Ruff, mypy, security scans and application smoke test were not run; no local checkout/runtime was available. Remote file writes are not test passes.
- Benchmark impact: unmeasured. This improves cancellation correctness; no throughput, task-success or token-efficiency improvement is claimed.
- Alternatives: (1) catch `BaseException` and aggregate all failures (rejected because it swallows cancellation); (2) catch `Exception` and let cancellation propagate (selected); (3) shield the entire reconciliation operation (rejected because callers must be able to cancel lifecycle work).
- Failure analysis: a cancellation during `start()` still enters the manager's cleanup path; if transport cleanup also fails, the manager retains the handle for a later explicit stop retry. Reconciliation does not retry tools or external writes.
- Next milestone: wire explicit reconciliation into the settings API with operator-visible lifecycle status, then run the focused manager/reconciliation suites and the real stdio fixture in a checked-out environment.


## Quality-gate record — 2026-12-12 (reconciliation cancellation boundary)

- Re-inspected the live manager and existing cancellation regression. The prior test proved cancellation propagated from the first start attempt, but did not explicitly prove that later enabled servers remain untouched.
- Added a multi-entry regression: cancellation from the first startup must propagate immediately, and the second enabled server must never be started.
- Test commit: `9e1eb9572b0a3f3b4726ee43008b97ea0a4009ad`.
- Verification: GitHub accepted the test update. Runtime pytest, Ruff, mypy, security scan and application smoke test were not run; no checked-out runtime is available in this session. A committed test is not a passing test.
- Benchmark impact: not measured. This pins the cancellation boundary and prevents accidental partial startup after cancellation; no performance or token-efficiency claim.
- Alternatives: (1) aggregate cancellation with ordinary startup failures (rejected; continues lifecycle work after caller cancellation); (2) propagate cancellation immediately (selected); (3) shield all starts and wait for convergence (rejected; removes operator cancellation control).
- Residual risks: transport cleanup after cancellation can still fail and requires explicit stop retry. The settings API and UI still edit configuration only; they do not expose manager reconciliation or live status. GitHub MCP is documented but not connected.
- No external MCP server or credentials used. No hosted CI changed. No production-readiness claim.
- Next milestone: wire a single application-owned MCP manager into FastAPI lifespan and expose loopback-only status/reconcile/start/stop operations, with explicit command/host allowlists and approval policy remaining outside the model.



## Quality-gate record — 2026-12-13 (catalog refresh cancellation)

- Re-inspected the current MCP manager, API wiring, registry, invocation host and reconciliation tests. The settings API still edits declarative configuration only; the live manager is not owned by the FastAPI application lifecycle.
- Added a regression test for cancellation during concurrent catalog discovery. The manager must propagate `CancelledError`, invalidate the previously cached catalog (capabilities are now unknown), mark the server unhealthy, and retain ownership of the connection for explicit cleanup.
- Commit: `bed9fac8e1e53eba751d7b4dcae3728b145fa286` (test only).
- Verification: GitHub accepted the test file update. Runtime pytest, Ruff, mypy, security scan and app smoke test were not run; this environment has repository connector access but no checked-out runtime. The test is committed, not reported as passing.
- Benchmark impact: not measured; this is lifecycle correctness coverage.
- Alternatives: (1) retain the old catalog after interrupted discovery (unsafe because capability freshness is unknown); (2) invalidate and mark the connection unhealthy while propagating cancellation (selected); (3) shield discovery to completion (rejected because operator cancellation must remain effective).
- Failure handling: the connection handle remains registered so an operator can retry `stop()`; automatic restart/replay is not attempted. A failed close still requires explicit cleanup and must block replacement startup.
- Remaining risks: no app-owned manager/lifespan wiring, no live lifecycle endpoints/UI, no durable task worker, and no runtime acceptance results. The manager remains an isolated library component; registry edits do not connect or disconnect servers.
- No GitHub MCP credentials or external MCP servers were used. No hosted CI configuration changed. No production-readiness claim.
- Next milestone: integrate one application-owned manager into FastAPI lifespan, then expose status and explicit reconcile operations behind loopback and lifecycle safety checks. Do not expose arbitrary tool invocation until effective grants and human approval are integrated.


## Quality-gate record — 2026-12-13 (FastAPI-owned MCP lifecycle)

- Re-inspected the FastAPI app, manager, registry, catalog, invocation host and approval store. The manager previously existed only as an isolated component; no app lifespan owned its connections.
- Added a FastAPI lifespan that creates one catalog, SQLite approval ledger, MCPHost and MCPManager, binds the invocation boundary before use, and closes managed connections during shutdown.
- Added loopback-only status/start/stop/reconcile routes. Lifecycle routes deliberately do not expose tool invocation. Starting/reconciling is explicit rather than triggered by registry edits.
- Added explicit executable and HTTPS hostname allowlists. Both are empty by default and are loaded from APP_MCP_ALLOWED_COMMANDS and APP_MCP_ALLOWED_HTTP_HOSTS.
- Added API regression tests for status without auto-start and rejection of an unknown server start. These tests are committed but were not executed.
- Updated .env.example and README with endpoint and operator guidance.
- Verification: GitHub file writes succeeded. Python tests, Ruff, mypy, security scan, smoke test and actual stdio mock handshake were not run because this session has no checked-out runtime. No runtime pass is claimed.
- Benchmark impact: unmeasured; lifecycle integration only.
- Residual risks: the product still has no authentication and must remain bound to loopback. Lifecycle routes are not yet covered by executed tests. There is no effective grant-management UI or invocation endpoint, and no OAuth flow. Shutdown errors can surface if a child process fails to close. Relative state paths assume the documented product working directory.
- Alternatives reviewed: per-request managers (rejected due to ambiguous connection ownership); one lifespan-owned manager with explicit operations (selected); separate supervisor service (deferred until durable worker semantics justify another process).
- Failure/recovery: manager stop retains ownership on close failure; reconciliation stops stale sessions before starting replacements; no automatic tool retries or external writes occur through these endpoints.
- No GitHub MCP credentials or external MCP servers were connected. No hosted CI configuration changed. No production-readiness claim.
- Next milestone: add operator-visible lifecycle controls to the MCP page and execute the focused manager/stdio fixture suites in a real checkout.


## Quality-gate record — 2026-12-13 (MCP lifecycle operator UI)

- Added live lifecycle controls to `/mcp`: status refresh, per-profile start/stop, and explicit reconcile. Start is disabled for disabled profiles. Removing a profile warns the operator to stop its connection first.
- Preserved the separation between configuration, connection lifecycle and tool grants. The UI explicitly states that connecting does not grant tool permissions.
- Fixed the endpoint field selector typo and added `tests/test_mcp_lifecycle_ui.py`.
- Documentation updated in `docs/MCP_SETTINGS_UI.md`.
- Commits: `302b10c9759851cdb00a1d6cc0e4c89f73c92e68`, `c93075aff8987adb99e153b2c161eaf467af38d8`, `882532ddbf73bdc05a2f157edddc9e94c75befcf`, `3ec493c5efb115f04328b52bc633f253fa9c50c2`.
- Verification: GitHub writes succeeded; tests, browser execution, lint, type checks, security scans and smoke test were not run because no checked-out runtime was available. No test pass is claimed.
- Benchmark impact: unmeasured; no task-success, usability or token-efficiency claim.
- Residual risks: no authentication beyond loopback restrictions; no effective tool-grant UI, credential vault or OAuth; no full two-server MCP acceptance run. Reconcile can start enabled entries and should only be used after reviewing profiles and allowlists.
- Three approaches reviewed: curl-only operations (safe but inconvenient), lifecycle controls in the existing settings page (selected), and a separate supervisor/dashboard (deferred as premature complexity).
- Failure cases considered: status refresh after failed operations, explicit rather than automatic reconcile, stop-before-remove warning, and clear separation of connection from authorization. Runtime cancellation/reconnect/failure testing remains outstanding.
- No external MCP server or credentials were used; hosted CI was unchanged; no release-readiness claim.


## Quality-gate record — 2026-12-13 (idempotent MCP stop invariant)

- Repository inspected: MCPManager.stop() invalidated the tool catalog after a successful close, but its already-disconnected/idempotent branch returned without clearing a possibly stale catalog or config fingerprint.
- Change committed: repeated stop now clears the fingerprint and invalidates that server's catalog even when no live connection handle exists.
- Regression test committed: start a server, verify its catalog exists, stop and verify invalidation; reinsert a snapshot and verify a second stop removes it.
- Commits: `c98e8e20c86e371f14ad6e43b1c9134a71e49f1c` (implementation), `7b0cd7e9e3b7d52adbce2b754dcbe54b338287f2` (test).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; repository connector access only, no checked-out runtime.
- Benchmark impact: not measured; no latency or token savings claimed.
- Residual risks: cooperative transport shutdown, ambiguous remote writes, OAuth and the full two-server acceptance suite remain incomplete. No GitHub MCP server was configured in the product; no hosted CI changed.

### Alternatives reviewed

1. Invalidate only after successful close: misses recovery with an absent connection handle.
2. Invalidate on every stop request (selected): idempotent and restores the disconnected invariant.
3. Retain catalogs across disconnect: rejected because cached schemas must not imply current server capabilities.


## Quality-gate record — 2026-12-13 (unhealthy MCP session recovery)

- Repository inspected: a capability refresh failure invalidated the catalog and marked the server unhealthy, but deliberately retained the transport handle for safe cleanup. The existing `start()` fast path returned that unhealthy status whenever the handle remained in `_connections`; consequently, `reconcile()` could not recover the server even when its configuration was unchanged.
- Change committed: an explicit start/reconcile now attempts to close an owned unhealthy session before replacement. If close fails, ownership is retained, the catalog is invalidated, and restart fails closed. On successful close, the old handle/fingerprint are removed and normal startup performs fresh capability discovery.
- Regression test committed: refresh failure retains the old handle; reconcile closes it and establishes a distinct healthy connection.
- Commits: `2bc3c11a0bf145c2a67ad7d70ef124979f01290f` (manager), `bb35fd11c30c6000593eb4bc40ef99362a299ead` (regression test).
- Verification: GitHub file updates succeeded. Runtime pytest, Ruff, mypy, dependency/security scans and application smoke test were not run; this session has repository connector access but no checked-out runtime. No test pass is claimed.
- Benchmark impact: not measured. This repairs a recovery path; no latency, success-rate or token-efficiency improvement is quantified.
- Remaining risks: a transport close can have ambiguous effects if the underlying process/session partially exits. The implementation retains the handle on close failure for operator retry and does not automatically retry tool calls. Reconcile remains explicit; no background supervisor is introduced.
- No external MCP credentials or GitHub MCP server were used. No hosted CI changes and no production-readiness claim.

### Alternatives reviewed

1. Return the existing unhealthy status: rejected because it makes recovery impossible through the documented reconcile operation.
2. Drop the handle and start a replacement: rejected because it can orphan a still-running subprocess/session if close fails.
3. Close the owned unhealthy handle first, retain it on cleanup failure, then create a fresh session (selected): preserves ownership and prevents overlapping sessions under one logical identity.


## Quality-gate record — 2026-12-13 (explicit MCP approval transition)

- Security finding: a pending ticket was sufficient to authorize a write on the next invocation. The caller could effectively turn ticket possession into approval; there was no distinct operator decision in the approval ledger.
- Change committed: approval rows now have a constrained `pending | approved | rejected` state. Existing SQLite databases are migrated additively with a `pending` default. The store exposes atomic, expiry-checked, one-time approve/reject transitions. Consumption now succeeds only for an approved ticket and still deletes the ticket atomically.
- Invocation host committed: explicit `approve()` and `reject()` methods added for both the durable SQLite store and process-local fallback. An unapproved ticket cannot authorize dispatch.
- Regression tests updated/added: pending tickets cannot be consumed; approval is one-time; rejection cannot later be approved or consumed; durable host recreation and concurrent consumption now require an explicit approve transition; in-memory replay and exact-argument tests updated.
- Commits: `3c7de300d0189f7e72f93f1290e74a36acd399f9` (SQLite state machine), `92c46ea25a4216d3877c30697845fa5d4e488e12` (host boundary), `0c0cb2813243fe802e0c774609c6c708657cdecd` and `d6152a345a7027a562688efe8d6ccc662c39cb86` (host tests), `9c5226624d7a1b40bdcfb3784ace30c7fe215bba` (durable store tests).
- Runtime pytest, Ruff, mypy, security scan and smoke test: not run; this session had GitHub connector access but no checked-out runtime. Changes are committed, not runtime-verified.
- Benchmark impact: no benchmark run; no model/task success or latency claim. Security acceptance criterion improved at code level: pending ticket possession is no longer approval.
- Remaining P0 gap: no operator-facing approval inbox/API/UI currently calls these explicit transitions. The product must not advertise human-approved MCP writes as usable until a trusted local approval surface displays the exact server/tool/arguments/risk and calls these transitions. Loopback-only alone is not a substitute for user authentication or CSRF protection against local hostile processes.
- Additional residual risk: current approval ledger stores only request digest and expiry, not a human-readable action snapshot or approver identity. That privacy-minimal design is insufficient for a professional audit workflow; next migration should store bounded redacted action metadata, decision timestamp, and approver/session identity without storing secrets. Keep ticket hashes only.
- No external MCP server, GitHub credentials, or remote side effects used. No hosted CI added.

### Alternatives reviewed

1. Treat possession of a random ticket as implicit approval (rejected; no human decision).
2. Add a separate durable pending/approved/rejected state machine with atomic transitions (selected; minimal additive migration and fail-closed dispatch).
3. Store full raw MCP arguments and server outputs in the approval DB (deferred; may persist secrets or sensitive payloads). Next iteration should store a redacted, bounded display snapshot and digest, with explicit secret-field handling.


## Quality-gate record — 2026-12-13 (provider-neutral model capability contract)

- Inspected the current Ollama adapter, settings, FastAPI app, MCP host tests and product status before changing code. The product still has a single Ollama chat implementation; the next safe step is a provider-neutral capability vocabulary, not pretending the current adapter is already a universal gateway.
- Added `models/capabilities.py`: typed, immutable capability records for provider/model/protocol, context/output limits, Chat Completions, Responses API, tool calls, parallel calls, structured output, streaming, reasoning controls, cancellation and token accounting. Each feature carries supported/unsupported/unknown plus evidence provenance. Unknown is never treated as supported.
- Added an Ollama `/api/show` metadata mapper. It reports only the model's declared tool capability and context metadata; it explicitly does not infer parallel calls, structured outputs, cancellation or token accounting. Metadata evidence is not an end-to-end contract pass.
- Added tests for conservative unknown profiles, reported Ollama metadata and malformed payload rejection, plus `docs/MODEL_CAPABILITIES.md` documenting probe alternatives and the failure taxonomy.
- Commits: `87c8ef28e84e225b371b04a144af19a196fc7ff9` (capability contract), `0de83cfb5bc6ffe0e7e35ea3016fe1affcffd5ac` (tests), `a050440791c64a1f4d6fa3c190be952bd72a68e3` (docs).
- Runtime pytest, Ruff, mypy, security scan and app smoke test: not run; this run has GitHub connector access but no checked-out Python runtime. The test files are committed, not reported as passing.
- Benchmark impact: not measured. This creates a common schema for future fair model comparison; no model success, quality or token savings are claimed.
- Alternatives: (1) provider-wide static assumptions (rejected: gateways and model IDs differ); (2) metadata-only capability inventory (selected as the safe initial slice); (3) active live feature probes on startup (deferred because they consume tokens and could trigger unintended model behavior). Future active probes must be explicit, synthetic, bounded and side-effect-free.
- Failure handling: malformed metadata fails closed; unknown capability remains unknown; no secrets or request payloads are stored in the profile. The app continues using the existing Ollama-specific chat path, so this is not yet multi-provider routing.
- Remaining risks: no active protocol contract suite, no trace persistence/classification integration, no Responses API or other provider adapters, no operator capability UI, and no executed tests. MCP human approval inbox/audit metadata remains the immediate P0 security gap from the previous session.
- No GitHub MCP server or external credentials were configured. No hosted CI changed. No production-readiness claim.
- Next milestone: add provider protocol contract fixtures (tool-call IDs, multiple calls, malformed/truncated arguments, tool-result association, streaming assembly and continuation), then add the approval inbox with redacted action snapshot and decision identity.


## Quality-gate record — 2026-12-13 (pinned kernel benchmark specification)

- Added a separate kernel/driver benchmark specification under `benchmarks/linux-kernel/`, with ten fixed categories: lifecycle, call graph, cleanup, locking, interrupts, DMA API, error paths, patch review, KUnit and build/debug diagnosis.
- Pinned source to upstream stable Linux `v6.12.121`, commit `9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4`; each run must retain the exact source SHA and task overlay hashes. Reference: https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux/%2B/refs/tags/v6.12.121
- Defined objective acceptance criteria, hard-failure security/regression rule, weighted scoring, repeat-run protocol, trace metadata and sandbox constraints. No private repository is assumed.
- Commit: `200bc489acc45c4337b3ca45471e949f97a52872`.
- Verification: specification reviewed against the upstream tag metadata; no benchmark runner, synthetic fixtures, build or model runs exist yet. No benchmark execution is claimed.
- Benchmark impact: baseline not run. This establishes a reproducible task contract only.
- Alternatives: (1) moving mainline branch (rejected: source drift); (2) pinned stable release (selected: repeatable security-maintained snapshot); (3) user-private source (rejected as default because it is not universally available and may be confidential).
- Next milestone: implement synthetic task fixtures and a runner that verifies source SHA, executes allowlisted checks in an isolated environment, and emits machine-readable per-task evidence.


## Quality-gate record — 2026-12-13 (general coding benchmark specification)

- Added a fixed ten-task general coding benchmark covering issue understanding, navigation, bug fixing, multi-file features, refactoring, debugging, tests, security review, documentation and independent patch review.
- Defined run manifest fields, hard-failure rules, weighted score, per-task evidence and failure taxonomy. Cursor/agent-product comparison remains a separate experiment from model-only comparison.
- Commit: `e0541a5c3d20051de70643663590ff6316e0e345`.
- Verification: specification committed; no runner, fixtures, validators or baseline runs exist yet. No performance or model superiority claim.
- Next milestone: implement a deterministic runner and synthetic seeded repositories, then execute a local mock-provider baseline before comparing configured real providers.


## Quality-gate record — 2026-12-13 (provider contract and trace foundations)

- Added a strict, provider-neutral normalizer for Chat-Completions-shaped assistant turns. It validates choice/message structure, unique tool-call IDs, JSON-object arguments, finish-reason consistency and exact tool-result ID association. Malformed/truncated arguments fail closed before dispatch.
- Added contract tests for multiple calls, malformed/truncated/non-object arguments, duplicate IDs, finish-reason mismatch and result association.
- Added a versioned diagnostic trace record with a stable failure taxonomy, bounded metadata, secret-key/bearer/key-value redaction and non-negative metric validation.
- Added focused operator/developer docs for both contracts.
- Commits: `7a140fc69df94291b25beed1dbd1cd24b47a3392`, `7154863bbe005dd9763d809e84888a515c3f997b`, `1aade5c0faeb805e876d26f9e7ac3896ba719bd` (provider contract); `3d5d06cbf268bbdc0ecbe9a63a07bc56dbf49f6b`, `3566a960cb1f3dee6caeb3bbd07b79a2703a2fa1`, `c9163eb8b021ecb1974cbc550c589855053dae07` (diagnostics).
- Verification: GitHub accepted all six file creations. No Python runtime/checkout is available through this connector-only session, so pytest, Ruff, mypy, dependency/security scan and application smoke tests were not run. These tests are committed, not reported as passing.
- Benchmark impact: no benchmark run. This creates reusable protocol correctness and failure-attribution foundations; no provider compatibility, task success or token-efficiency improvement is claimed.
- Alternatives reviewed: (1) let each provider adapter parse tool calls independently (rejected as duplicated validation); (2) normalize to one strict internal contract (selected); (3) trust provider JSON and rely on downstream schema checks (rejected because malformed IDs/arguments can corrupt orchestration). For diagnostics: raw request/response logging (rejected due to leakage), unrestricted structured metadata (rejected due to untrusted payload size), bounded allowlisted trace fields with defensive redaction (selected).
- Failure/recovery: truncated arguments are rejected; no partial tool dispatch or automatic replay. Trace serialization bounds depth and collection sizes. Redaction is not a substitute for only emitting explicitly safe metadata.
- Remaining gaps: streaming delta assembly, continuation state machine, actual provider adapters/probes, trace persistence/correlation, approval inbox/audit identity, executable full MCP acceptance suite and benchmark runner remain incomplete. MCP approval UI is still the immediate security priority.
- No GitHub MCP server or credentials were configured. No hosted CI was added. No production-readiness claim.
- Next milestone: add the trusted approval inbox with redacted action snapshots and approver identity, then run the focused Python/MCP suites in a real checkout before expanding provider adapters.


## Quality-gate record — 2026-12-13 (approval transition test correctness)

- Re-inspected the durable approval store, host boundary and approval regression suite after the prior approval-state migration.
- Found a test defect: two async host tests called `MCPHost.approve()` without awaiting its coroutine. In Python, the coroutine object is truthy, so those assertions did not execute the approval transition at all; the subsequent dispatch test could therefore fail for the wrong reason while the test appeared to approve.
- Fixed both assertions to await the explicit approval transition. This ensures the restart-survival and cross-host single-consumption tests actually exercise the persisted `pending -> approved` state before dispatch.
- Commit: `9b7978807be909baacf1e3dd77487257efc3d28b`.
- Verification: change accepted by GitHub. No checked-out runtime is available in this connector session; pytest, Ruff, mypy, security scan and smoke test were not run. The test correction is committed, not reported as passing.
- Benchmark impact: none measured. This is approval-gate regression-test validity, not a task benchmark result.
- Alternatives: (1) leave implicit truthiness (rejected: coroutine is never awaited); (2) change host API to synchronous (rejected: host approval is an async interface shared by in-memory and durable stores); (3) await at call sites (selected: preserves interface and correctly tests the awaited operation).
- Failure analysis: without the await, the DB row remains pending and tool dispatch is denied; this can create a false test signal. No external side effects were triggered. The remote-call ambiguity/no-retry rule remains unchanged.
- Remaining P0 gaps: a trusted approval inbox/API/UI with exact redacted action scope and approver identity is still absent; no effective per-tool grant management surface, OAuth/secret vault, or executed two-server MCP acceptance suite. Do not enable consequential MCP writes in a real workflow until a trusted approval surface exists.
- No GitHub MCP credentials/server were connected; no hosted CI was added; no production-readiness claim.
- Next milestone: implement approval records with bounded redacted display metadata and decision identity, then expose a loopback-protected approval inbox that can approve/reject only the exact reviewed request. Execute the focused tests in a real checkout before enabling writes.

- Follow-up correction: the first API update replaced only the first matching assertion. A final content inspection caught the remaining cross-host assertion; it was also changed to `await` in commit `6203e06299fef4a1b4886e760709836f98be4e3a`. Both host-level approval calls are now awaited in the committed test file.


## Quality-gate record — 2026-12-13 (diagnostic redaction regression)

- Inspected the provider capability contract, Chat-Completions normalizer, diagnostic trace schema and existing focused tests.
- Found a concrete defect in `models/diagnostics.py`: over-escaped regular-expression sequences meant whitespace/token separators and replacement backreferences were interpreted incorrectly. The existing test did not assert the complete redacted output.
- Fixed bearer-token and inline key/value matching, added word boundaries, and corrected capture-group substitution. Added regression cases for token/password/API-key separators and bearer values.
- Commits: `3dc374c81d70972fac072c3d285dee57cd801009` (fix), `91906743eab2dff8f638b31b8d8390b059a07820` (tests).
- Verification: source and test files were written through the repository connector. Python/pytest, Ruff, mypy, dependency/security scans and app smoke test were **not run** because this environment has no checked-out repository/runtime. No test pass is claimed.
- Benchmark impact: not measured. The fix should reduce accidental secret leakage in diagnostic metadata; no quantified privacy or performance claim is made.
- Residual risks: structured redaction cannot guarantee detection of arbitrary secrets embedded in unstructured text, encoded payloads or novel credential formats. Callers must continue to avoid attaching raw prompts, files and tool outputs. Add provider-specific redaction fixtures and property-based fuzzing in a runnable checkout.
- No external MCP server or GitHub credential was used. No hosted CI was added or changed.

### Alternatives considered

1. Keep caller-side filtering only: insufficient because a diagnostic record may be created by multiple components.
2. Correct bounded regex redaction at the trace boundary (selected): minimal change, preserves the current schema and catches common bearer and key/value forms.
3. Replace free-form metadata with a strict typed allowlist: stronger privacy boundary, but requires coordinated schema/API migration. This remains the preferred hardening direction before diagnostics become broadly persisted.

### Next milestone

Run the full focused provider/MCP test suites in a real checkout, then wire a user-triggered model capability probe to the provider adapter with synthetic prompts, explicit consent, strict deadlines and sanitized results. Continue MCP approval-boundary work; do not treat connector writes as test evidence.


## Quality-gate record — 2026-12-13 (prefixed credential redaction)

- Re-inspected the diagnostic serializer and focused tests after the previous regex repair.
- Expanded inline credential matching for prefixed names: `access_token`, `refresh-token`, `client_secret`, `private_key` and `x-api-key`. URL query values stop at `&` so subsequent parameters are preserved.
- Added parametrized regression cases for these forms, including URL query credentials. Updated the diagnostic trace documentation.
- Commits: `6e82623d9e8a7d1742135d1c46881b2840a6c6f2` (matcher), `d4a781a8e1a07b45b01c3a115b6d4766426bae18` (tests), `54e6ba4ad98c0f4745b9cc3e2913adb71b6c3486` (regex escaping correction), and the documentation update immediately preceding this status record.
- Verification: GitHub accepted the source, test and documentation updates. **No Python tests, Ruff, mypy, secret scan, dependency audit or app smoke test were executed**; this connector session has no checked-out runtime. No pass is claimed.
- Benchmark impact: none measured. This adds regression coverage for common credential naming conventions; it does not establish comprehensive secret detection.
- Failure analysis: matching remains best-effort and cannot reliably detect arbitrary encoded, split, obfuscated or novel credentials. Never log raw prompts, files, environment values or tool outputs. Typed allowlisted metadata remains the stronger future boundary.
- Alternatives: (1) exact key-name matching (misses prefixed keys); (2) broaden bounded key-value patterns (selected, compatible); (3) remove free-form metadata (stronger but requires a versioned schema migration).
- No external MCP server or GitHub credentials were connected; no external side effects and no hosted CI changes.
- Next: execute focused tests in a clean checkout; implement an operator-visible, identity-attributed approval inbox before enabling consequential MCP writes.


## Quality-gate record — 2026-12-14 (bounded streaming assembly contract)

- Inspected the provider capability profile, Chat-Completions normalizer, diagnostics, MCP invocation host and existing tests. The protocol normalizer handled completed responses, but there was no explicit incremental contract for streamed tool-call fragments.
- Added `models/stream_contract.py`: a pure single-choice Chat-Completions-style delta assembler. It merges interleaved tool calls by index, preserves fragmented IDs/names/arguments, enforces event/content/argument bounds, rejects malformed fragments and duplicate identities, and validates complete JSON-object arguments only at finalization.
- Added focused tests for interleaved multiple calls, content assembly, truncated arguments, duplicate IDs, argument-size limits and one-shot finalization. Added `docs/STREAMING_CONTRACT.md` with explicit protocol scope and non-goals.
- Commits: `b314047b09079f91aa763cbdb584b41d5895081f` (assembler), `0d5c6ab162883f70226cc662c107bafbaeda1357` (tests), `5e1303a11af13c91e2d76a7ea011eb045ce30881` (docs).
- Verification: fetched all three committed files back from GitHub and checked their content/paths. **Pytest, Ruff, mypy, dependency/security scans and application smoke tests were not run** because this session has no checked-out Python runtime. No test pass is claimed.
- Benchmark impact: not measured. This fills one provider-protocol contract gap; no provider compatibility, task success, latency or token reduction is claimed.
- Alternatives: (1) let each adapter independently concatenate fragments (rejected: duplicated parsing and inconsistent bounds); (2) one pure bounded accumulator shared by adapters (selected); (3) add an async transport/SSE client now (deferred: network framing, provider quirks and cancellation need a real adapter and conformance tests).
- Failure/recovery: malformed or truncated arguments fail at finalization and must never be dispatched. A stream that exceeds limits fails closed. Cancellation/network disconnect is not handled by this pure parser; the caller must discard the incomplete turn. No automatic replay of potentially side-effecting calls.
- Remaining gaps: actual provider adapters and active capability probes, streaming continuation state machine, trace persistence/correlation, identity-attributed approval inbox, GitHub+mock two-server MCP acceptance run, and benchmark runner/baseline remain outstanding. The approval inbox remains the P0 MCP write-safety gap.
- No external MCP server or GitHub credentials were configured. No hosted CI was added. No production-readiness claim.


## Quality-gate record — 2026-12-14 (terminal stream boundary)

- Re-inspected the existing provider capability contract, strict completed-turn normalizer, diagnostic redactor, MCP host/approval boundary and streaming assembler/tests before changing code.
- Found a stream-state gap: after receiving a non-null terminal `finish_reason`, the assembler still accepted additional content or tool-call fragments. A late fragment could mutate a completed turn and, if the caller finalized later, introduce tool arguments that were not part of the terminal provider response.
- Changed `ChatStreamAssembler.feed()` to reject every subsequent event after a terminal finish reason. Added regressions for both late content and late tool-call fragments. The rejection occurs before any additional accumulation; callers must discard the incomplete/invalid turn and must not dispatch it.
- Commits: `eca117d6b2f92af33f0f3cf18636d02f0e5a1d82` (implementation), `d9c7c0813e72b1d4fe4f185ccd2cc554fcc24884` (tests).
- Verification: GitHub accepted both file updates and the resulting files were fetched/reviewed before editing. No Python checkout/runtime is available in this connector-only session: pytest, Ruff, mypy, security/dependency scans and app smoke tests were **not run**. No test pass is claimed.
- Benchmark impact: not measured; this is a protocol-state correctness regression fix, not a model-quality or task-success result.
- Alternatives considered: (1) silently ignore post-terminal events (rejected: hides provider framing/state defects); (2) reject and invalidate the turn (selected: fail-closed and prevents late tool dispatch); (3) accept events until explicit transport EOF (rejected for this protocol contract because finish_reason already marks choice completion).
- Failure/recovery: a provider emitting a late chunk now produces a protocol error. The caller must discard that turn and record a sanitized provider-protocol failure. No partial tool invocation or automatic replay is permitted. Network cancellation and SSE framing remain adapter responsibilities.
- Remaining risks: streaming contract is still not connected to a real provider adapter; no runtime tests were executed. The app remains Ollama-specific, not a complete multi-provider gateway. MCP approval inbox/identity UI, complete two-server MCP acceptance execution, task runner/repository sandbox, benchmark runner and VS Code extension remain incomplete. No GitHub MCP server credentials were configured, no hosted CI was added, and no production-readiness claim is made.
- Next milestone: execute focused provider/MCP suites in a clean checkout, then wire a user-triggered, side-effect-free capability probe and durable diagnostic trace integration while continuing the trusted MCP approval inbox.


## Quality-gate record — 2026-12-14 (local capability probe)

- Inspected the provider-neutral capability contract, Ollama adapter, API routing and existing capability/diagnostic/protocol tests before implementation.
- Added `OllamaProvider.show_model()`, using the already-validated loopback URL, redirects disabled, environment proxy use disabled and the existing bounded timeout. It sends only the model identifier to Ollama `/api/show`; no prompt or model inference is performed.
- Added `GET /v1/models/{model_id}/capabilities`. It checks the exact identifier against the locally installed model list before requesting metadata. Unknown and unsupported features retain their explicit evidence state; the route does not claim that metadata proves actual tool-call or streaming conformance.
- Added API regressions for successful mapping, rejection of an uninstalled model without probing it, and malformed metadata fail-closed behavior.
- Commits: `2cf270c08759cbc5721aafeb65d2cc7d8898cddf` (provider), `6ab7b59bca207fbe06e318c1a05d22179012aafa` (API), `39d121e9ec441dd99a069f26813eeef2b1792032` (tests), followed by documentation.
- Verification: source files and resulting GitHub commits were accepted and fetched for inspection. Runtime pytest, Ruff, mypy, security/dependency scans and application smoke tests were **not run** because this session has GitHub connector access but no checked-out Python runtime. No pass is claimed.
- Benchmark impact: no model-task benchmark was run. The endpoint makes provider metadata inspectable and establishes a safe starting point for later user-triggered protocol probes; no quality, token-cost or latency gain is claimed.
- Alternatives: (1) infer capabilities from model names (rejected as unreliable); (2) inspect Ollama model metadata only (selected as side-effect-free first slice); (3) send synthetic tool/streaming prompts (deferred because it performs inference, consumes resources and needs explicit user-triggered test semantics).
- Failure/recovery: unavailable Ollama returns a sanitized 503; uninstalled models return 404 before metadata access; malformed metadata returns 502. No automatic retries or cloud fallback. Metadata can be stale or overstate actual runtime behavior.
- Remaining risks: endpoint and tests still need runtime execution; provider remains Ollama-only; full multi-provider contract probes, diagnostic persistence, two-server MCP acceptance suite, durable task runner, repository sandbox, VS Code extension and general benchmark runner remain incomplete. No GitHub MCP credentials were configured and no hosted CI was added.
- Next milestone: run the focused model/MCP test suites in a clean checkout, then add an explicitly user-triggered, bounded protocol conformance probe for tool-call IDs, multiple calls, malformed arguments, streaming assembly and cancellation.


## Quality-gate record — 2026-12-14 (fixed benchmark specifications)

- Inspected the product README, status matrix and prior benchmark/provider work. The general coding benchmark was already described in prose, but no machine-readable task suite or pinned Linux kernel/driver suite existed.
- Added `benchmarks/general-coding-10.yaml` with ten domain-neutral task contracts, fixed scoring weights, repeated-run policy and hard-failure rules.
- Added `benchmarks/linux-kernel-driver-10.yaml` with ten requested kernel/driver categories and a source pin to Linux stable v6.12.120: commit `fa3ff5a9ce6f5ada4510bda0d8b891018a0be4b7`, tree `41438671073b5601c640ce6c12909d3559f4c5ff`. The run protocol requires verifying both IDs before use and disabling network during task execution.
- Added `benchmarks/README.md` separating model-only comparison from product/harness comparison and defining run-manifest evidence requirements.
- GitHub accepted the three file creations: `5ec2bf1c423d9c11b99e246130da5084f956d59a`, `765b893cd5f6281c1fcb0c056c7176dcca2ad1f9`, `66cd88a0fc15e75a0649a97da1b36d90417ed883`.
- Runtime verification: no local checkout or execution runtime is exposed through this connector session. No YAML parser, pytest, Ruff, mypy, secret/dependency scan, app smoke test, kernel fetch or benchmark run was executed. These are specifications only; no pass rate or model-quality claim.
- Alternatives considered: (1) prose-only rubric (rejected: hard to version/parse); (2) YAML task contracts plus a separate runner (selected: readable and machine-consumable without prematurely coupling to one harness); (3) benchmark embedded in product code (rejected: would mix evaluation data with runtime behavior).
- Failure/recovery: source mismatch must stop a run; every run uses a fresh disposable worktree; network and external side effects are disabled; a failed or cancelled run must not be counted as a score. Three repeats reduce but do not eliminate stochastic variance.
- Remaining risks: task specifications need seeded synthetic fixtures, gold validators and deterministic runner; kernel tasks need source-specific setup and build prerequisites. The existing approval inbox and live MCP grant UI remain higher-priority security gaps. No GitHub MCP server credentials were configured; no hosted CI was added.
- Benchmark impact: benchmark coverage is now specified but no measurements exist. Next milestone is a small deterministic runner plus one seeded task fixture and machine-readable evidence output, while continuing the MCP approval boundary remediation.


## Quality-gate record — 2026-12-14 (trusted approval inbox design)

- Re-inspected `mcp/host.py`, `mcp/approval_store.py`, `mcp/policy.py`, the FastAPI MCP configuration router and the benchmark specifications.
- Confirmed the current durable approval ledger stores only a ticket hash, request digest, expiry and state. The host has explicit approve/reject methods, but the API/UI has no trusted operator inbox or identity-attributed audit path. The current loopback API only edits declarative server configuration.
- Added [ADR-0004](docs/ADR-0004-trusted-mcp-approval-inbox.md), selecting bounded locally generated action metadata plus authenticated operator decisions. It explicitly rejects exposing ticket approval over unauthenticated loopback HTTP and rejects storing/rendering raw arguments.
- Commit: `81eff634b50be96eabb1179c29dfb0a0da99fb2c`.
- Alternatives reviewed: ticket-only loopback endpoint; raw argument persistence; and a bounded redacted metadata record with authenticated decisions (selected). Failure/recovery cases include restart between approval and dispatch, concurrent decisions, expiry, catalog changes, duplicate submission and ambiguous remote timeout.
- Verification: fetched the source files and reviewed their current contents; verified the documentation commit through GitHub. No local checkout is available (a network clone attempt failed because this runtime cannot resolve github.com). Therefore no pytest, Ruff, mypy, security/dependency scan, smoke test, migration test or benchmark was run. This is a documentation/architecture commit only; no implementation or test pass is claimed.
- Benchmark impact: none measured; no baseline scores exist. The ADR adds a concrete security acceptance gate, not coding-agent capability.
- Remaining risks: the authenticated inbox, decision identity, persisted safe action metadata, API/UI, migration and negative tests are still unimplemented. Do not enable consequential MCP writes in a real workflow. GitHub MCP credentials/server are not configured; no hosted CI was added; no production-readiness claim.
- Next milestone: implement the approval metadata migration and read-only inbox first, then add authenticated decision handling and exact-scope regression tests before enabling any writes.


## Quality-gate record — 2026-12-14 (diagnostic metadata resource bound)

- Repository inspected: provider capability metadata probing and the versioned diagnostic trace schema were already present, but recursive trace redaction bounded each collection and depth without a single global node budget. A maliciously wide nested metadata object could therefore multiply work and serialized output.
- Change committed: diagnostic redaction now shares a 1,000-node traversal budget across the entire object graph, retains per-container item and string limits, and replaces NaN/Infinity with a safe marker so downstream JSON serialization remains deterministic.
- Regression tests committed: wide nested metadata stops at the global budget; non-finite numeric values are not emitted.
- Commits: `b5a6d9de4fe352a30140a9ff120866d5ad4cd4b7` (implementation), `66fcacdce6074b5fdda96ea25cec549664f32185` (tests).
- Runtime pytest, Ruff, mypy, security scan and application smoke test: not run; this session has GitHub connector access but no local checkout/runtime.
- Benchmark impact: not measured. This is a bounded-resource/security correction; no task-success, latency or token-cost gain is claimed.
- Residual risks: Python object construction happens before redaction, so callers must still avoid attaching raw prompts, files or arbitrary tool payloads. Redaction is defense-in-depth, not an authorization boundary. Trace records are not yet wired into task execution or persisted.
- No GitHub MCP server was configured or called. No hosted CI configuration changed.
- Alternatives reviewed: (1) per-container caps only (rejected: multiplicative growth), (2) one shared traversal budget (selected: deterministic upper bound), (3) serialize first and truncate bytes (rejected: may spend unbounded traversal/serialization work and can cut JSON mid-token).

- Follow-up review caught over-escaped regex literals in the first implementation commit; corrected them before closing this session and verified the fetched source contains active word-boundary/whitespace patterns. Correction commit: `ff9e6ad8bc1f31ea6c1c558c59a6301ae38f352c`. Runtime regression tests still need to confirm all existing inline-secret cases.


## Quality-gate record — 2026-12-14 (kernel benchmark snapshot consistency)

- Repository inspected: the kernel suite README described stable v6.12.121 while the machine-readable task manifest and top-level benchmark README still pinned v6.12.120. This could cause benchmark runs to silently use a different source snapshot than the documented suite.
- Verified the upstream stable tag metadata on 2026-12-14: v6.12.121 resolves to commit `9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4` and tree `1326e24bcef89c5d249132ed3463463adcffe71e`. The prior v6.12.120 pin was independently confirmed as commit `fa3ff5a9ce6f5ada4510bda0d8b891018a0be4b7` and tree `41438671073b5601c640ce6c12909d3559f4c5ff`; this was a genuine version mismatch, not an unverified typo.
- Updated `benchmarks/linux-kernel-driver-10.yaml` and `benchmarks/README.md` to the same v6.12.121 commit/tree. The suite-specific README already used the v6.12.121 commit.
- Commits: `fca97c82852025e0bdea696ed81a309a8642875c` (manifest), `735ab822ab2c915ff030829e3c9529d53368b217` (benchmark README).
- Verification: upstream tag metadata checked and both updated files accepted by GitHub. No local checkout is available; manifest tests, source fetch-and-tree verification, Ruff, mypy, security scan and benchmark runner were not executed. No baseline model runs are claimed.
- Design alternatives: (1) downgrade all docs to v6.12.120 (rejected because the suite-specific README already selected v6.12.121); (2) advance manifest and shared benchmark docs to the documented v6.12.121 pin (selected); (3) maintain multiple snapshots (rejected because it complicates reproducibility without an explicit multi-version experiment).
- Failure/recovery: every run must verify both commit and tree before task setup and fail closed on mismatch. A tag moving or mirror disagreement must not trigger automatic fallback to a nearby version.
- Benchmark impact: improved reproducibility only; no agent accuracy, latency, token or task-success measurement exists yet.
- Remaining risks: task fixtures, gold validators and runner are still planned; no benchmark baseline exists. MCP approval inbox/authenticated decision remediation remains a higher-priority product security gap. No GitHub MCP server credentials were configured, no hosted CI was added, and no production-readiness claim is made.


## Quality-gate record — 2026-12-14 (capability evidence correction)

- Re-inspected the provider-neutral capability contract and Ollama metadata mapper. Found two overclaims: Ollama's model metadata was labeled as runtime-observed tool calling, and native streaming was marked supported even though this probe does not exercise a stream.
- Corrected tool calling evidence to `declared` (the server-reported model metadata is not a conformance test). Streaming now remains `unknown` until a runtime contract probe exists. This preserves the distinction between advertised capability and tested behavior and prevents orchestration from relying on an unverified stream.
- Added regression assertions for both evidence states.
- Commits: `5b898d012aa1bf443706ed49fce77ee7181e0f40` (mapper), `6a4a0fa61220bb2e20ae35e18af20bf81afe62f4` (tests).
- Verification: both updated files were fetched back from GitHub and their expected changes confirmed. **Pytest, Ruff, mypy, security/dependency scans and application smoke tests were not run**; no local checkout/runtime is available in this session. No test pass is claimed.
- Benchmark impact: no benchmark was run. This reduces false-positive capability claims; it does not establish provider compatibility or improve measured task success.
- Alternatives: (1) keep metadata-derived booleans as observed (rejected: conflates declarations with behavior); (2) label metadata as declared and leave unprobed behavior unknown (selected); (3) run inference during every metadata lookup (rejected: hidden cost and side effects; runtime conformance must be an explicit bounded action).
- Failure handling: downstream orchestration must treat unknown as unavailable for mandatory features and use a documented fallback or stop. A future runtime probe must be explicit, bounded, sanitized and separately report its test evidence.
- Remaining risks: only Ollama metadata inspection exists; no general provider adapter or active tool-call/streaming probe is wired. Trusted MCP approval inbox/authenticated operator decisions, two-server MCP acceptance execution, task runner, repository sandbox, VS Code extension and benchmark runner remain incomplete. GitHub MCP credentials/server are not configured; no hosted CI was added; no production-readiness claim.
- Next milestone: implement the authenticated, read-only MCP approval inbox metadata path from ADR-0004, then run focused provider and MCP contract suites in a clean checkout before enabling any consequential operation.


## Quality-gate record — 2026-12-14 (provider diagnostics contract)

- Inspected the current app, Ollama metadata endpoint, product README/status and benchmark specification. The app currently supports local Ollama chat and a metadata-only capability probe; no evidence supports claiming runtime conformance for tool calling or streaming.
- Added `schemas/diagnostic-trace-v1.schema.json`: strict allowlisted trace fields, bounded evidence, explicit failure taxonomy, and no prompt/completion/header/environment/raw-error fields.
- Added `docs/provider-capability-contract.md`: declared vs observed vs unknown capability evidence, ten provider contract cases, local/cloud probe boundaries, three architecture alternatives, and replay/idempotency failure considerations.
- Commits: `e98b9cf53f318bb83bfb0f49c51400e2d27d998a` (schema), `131b3dfc452867eff84ae14f637a9b444f1c493a` (contract documentation).
- Runtime tests, schema validator, lint, type checks, security scan and app smoke test: **not run**; repository access is through GitHub connector only and no local checkout is available in this run.
- Benchmark impact: none measured; no model/provider baseline or task success claims.
- Remaining risks: trace producers do not yet enforce this schema; redaction is a producer responsibility; provider contract tests and Linux benchmark execution remain outstanding. Existing MCP approval boundary remains a priority and was not changed in this session.
- Quality-gate outcome: repository/API review and commit verification passed; automated quality gates not run. No hosted CI added or modified.
- Next milestone: implement typed trace emission and mocked provider contract tests, then exercise the existing MCP approval boundary against malformed and replayed requests.


## Quality-gate record — 2026-12-14 (provider capability contract coverage)

- Inspected the current Ollama metadata probe, provider-neutral capability model and diagnostic trace serializer before changing the product. The existing endpoint checks exact installed-model membership and only exposes metadata; it does not prove runtime tool/streaming compatibility.
- Added `tests/test_model_capability_contracts.py`: conservative unknown-profile serialization; distinction between declared and unknown capabilities; malformed metadata rejection; context-length type/range edge cases (including Python bool-as-int); secret redaction in nested trace metadata; strict non-negative integer metrics; non-finite number handling.
- Commits: `82dafa72d41306e27dd1c78d2148e33e3491a24c` (tests), `21ec7522b1262fd26d3b539614c82af611f90cd7` (typed failure-category correction).
- Execution: tests, lint, type checks, security scan and smoke test were **not run**. This environment has GitHub repository write access but no checked-out Python runtime. The commits are not evidence of passing tests.
- Quality gate result: repository inspection and diff-by-content review only; automated gate **not executed**.
- Benchmark impact: none measured; benchmark remains specification-only with no scored baseline.
- Design alternatives considered: (1) infer all OpenAI-style capabilities from endpoint naming, (2) mark every feature unsupported until runtime probes, (3) preserve tri-state evidence (observed/declared/unknown) and add a separate runtime contract suite. Retained (3): it avoids false positives without disabling useful provider-declared features. The tests now guard this distinction.
- Failure/recovery review: malformed or missing metadata must fail the probe rather than silently claim support; a future runtime probe must have a deadline, cancellation and no side-effect tools. Provider outages should leave the last known profile explicitly stale rather than silently upgrade unknown to supported.
- Remaining risks: runtime protocol contracts (tool-call IDs, multiple calls, streaming assembly, cancellation, usage accounting) still need mocked provider tests; non-Ollama providers and model profile configuration are not implemented. MCP approval boundary and live settings UI remain higher-priority integration gaps.
- Next milestone: implement deterministic mocked provider contract tests and a versioned diagnostic trace export endpoint, then execute the full quality gate in a local checkout before adding another workflow.


## Quality-gate record — 2026-12-14 (benchmark evidence contract)

- Repository inspection confirmed that both fixed benchmark suites are specifications only: no runner, fixtures, validators or baseline scores exist. The kernel suite pins Linux stable v6.12.121 to commit `9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4` and tree `1326e24bcef89c5d249132ed3463463adcffe71e`; each run must verify both before execution.
- Shipped `benchmarks/evaluation-run.schema.json`: a strict JSON Schema 2020-12 run manifest requiring source identity/dirty state, model/provider and capability profile, harness/prompt versions, tool grants, sandbox/network posture, validation evidence, safety flags, metrics and failure classification.
- Shipped `benchmarks/example-unscored-run.json`: explicitly marked unscored with unknown metrics null. It is a schema example, not a run or baseline.
- Updated benchmark protocol: unscored runs excluded from aggregates; reject dirty or mismatched baselines, missing validation evidence and hard safety failures.
- Verification: repository connector confirmed each file write and returned commit IDs; no local checkout was available, so JSON Schema validation, pytest, Ruff, mypy, security scan and app smoke tests were NOT run. No claim of passing tests.
- Benchmark impact: none measured; this makes future comparisons auditable and prevents fabricated/mismatched records, but does not improve agent task pass rate by itself.
- Alternatives considered: free-form Markdown reports (easy but non-machine-auditable); strict versioned JSON Schema (selected for deterministic validation and aggregation); database-only run storage (deferred because portable exports and reviewable artifacts matter first).
- Residual risks: JSON Schema format validation requires an explicit format checker in the eventual runner; schema alone cannot prove evidence references exist or traces are sanitized. The runner must verify referenced artifacts, recompute source identity and enforce safety gates before scoring.
- No external side effects, MCP server connections, credentials, hosted CI changes or curriculum edits. No local runtime test was possible.


## Quality-gate record — 2026-12-14 (provider tool-call contract)

- Tightened `normalize_chat_completion`: Chat Completions tool calls must explicitly use `type: function`; turns above 128 tool calls are rejected before argument parsing.
- Regression cases committed for missing/unknown/malformed discriminators and 129-call input.
- Commits: `efebfb60281015970e531fcc4041940f47ce0c45` (implementation), `53122c0b4e1824800a0bf07d5019492e3e6b4757` (tests), `75865281f391c84a8326ecb8773f50a06e656cc9` (addendum).
- Runtime quality gate: not run. GitHub clone unavailable in the execution environment (DNS resolution failure); pytest, Ruff, mypy, scans and smoke tests remain unverified. No hosted CI or benchmark scores added.
- Residual risks: no argument byte/depth budget at this boundary; per-tool JSON Schema and policy checks remain mandatory downstream. A malformed provider turn is not retryable as a tool action.
- Alternatives: trust the nested `function` shape (rejected); accept unknown discriminators (rejected); normalize protocol-specific payloads at adapters and require canonical function type here (selected). The 128-call cap is a defensive bound pending workload measurements.
- Benchmark impact: no measured score change; future model/provider runs share this stricter protocol boundary.


## Quality-gate record — 2026-12-15 (approval clock regression recheck)

- Re-inspected the durable MCP approval ledger after comparing the implementation with the existing boolean-clock regression tests. The current source still used `isinstance(now, (int, float))` in reject and consume, despite an earlier status entry claiming exact-type validation. Since Python booleans are integers, those paths could accept `True`/`False` as timestamps.
- Corrected both remaining paths to require exact `int` or `float` types and retain finite-number validation. The existing test suite already contains parameterized boolean rejection cases for approve, reject and consume; no new tests were needed for this exact regression.
- Implementation commit: `fb08db87c848afe32268102c26faa9acc2d1b9ce`.
- Verification: GitHub accepted the source update. A local checkout is unavailable (the runtime cannot resolve github.com), so pytest, Ruff, mypy, security scans and smoke tests were not run. The existing tests are committed but remain unexecuted here; no pass is claimed.
- Alternatives: coercion was rejected (preserves ambiguity); `isinstance` was rejected (accepts bool); exact numeric type checks plus finite checks were selected consistently across all transitions.
- Failure handling: invalid clock inputs fail before database transactions or state changes. This is not an authentication mechanism and does not close the missing trusted approval inbox/identity/CSRF gap.
- Benchmark impact: none measured. This is approval-boundary input hardening, not a model or task-success improvement.
- Remaining risks: trusted operator identity, read-only approval metadata inbox, decision audit and their negative tests remain unimplemented. No MCP server credentials were configured, no hosted CI was changed, and no production-readiness claim is made.
- Next milestone: implement bounded non-secret approval metadata with a read-only inbox; keep decision routes disabled until local authentication and CSRF protections are available.


## Quality-gate record — 2026-12-15 (provider argument complexity boundary)

- Re-inspected the existing provider response normalizer and contract tests before changing behavior. The parser already bounded calls per turn and rejected malformed JSON, but it did not cap each argument string, parsed JSON complexity, or call-ID length. A provider could therefore return a single very large or deeply nested argument document before tool-schema validation.
- Implemented under `agent-platform/`: 64 KiB UTF-8 argument cap, 32-level nesting cap, 10,000-node cap using iterative traversal, 256-character call-ID cap, and explicit `RecursionError` normalization to `ProviderProtocolError`. Bounds are checked before any tool dispatch; downstream JSON Schema and grant checks remain mandatory.
- Added regressions for oversized payloads, deeply nested JSON, duplicate tool-result IDs and oversized call IDs.
- Commits: `768bf0715fe8503340ade0af2170fa6aa2d92e58` (initial implementation), `a22f6fbf6de62ce37fca4acd0b53430d6397979d` (indentation correction), `a93e6e5f1a42e9299c1ab1124cf2fba56ad69fec` (tests).
- Verification: fetched the committed source and test files through GitHub after each write. **No local checkout/runtime is available in this run; pytest, Ruff, mypy, security/dependency scans, application smoke tests and benchmark runs were not executed. No automated pass is claimed.** A source review found and corrected an indentation error in the first implementation commit before adding tests.
- Alternatives considered: (1) trust provider limits (rejected: endpoint behavior varies); (2) parse then truncate serialized arguments (rejected: parsing itself can consume excessive resources); (3) cap encoded bytes before parsing and cap parsed depth/nodes iteratively (selected). A parser streaming/token-level limit would reject earlier within the accepted 64 KiB bound but adds dependency/complexity without current evidence.
- Failure/recovery: oversized or malformed arguments fail closed as protocol errors; do not retry as a tool call. Tool schemas and policy checks must still run after normalization. The bounds are conservative starting budgets and should be revised only from measured legitimate workload distributions.
- Benchmark impact: none measured; this hardens the model-to-tool boundary but does not establish task success, provider conformance or token savings. The fixed general and Linux benchmark suites remain specifications without executed baselines.
- Remaining risks: no complete multi-provider gateway, authenticated MCP approval inbox, live GitHub MCP server, full two-server MCP acceptance run, repository sandbox or VS Code extension. GitHub connector repository access is available, but no GitHub MCP server credentials were configured. No hosted CI was added and no production-readiness claim is made.
- Next milestone: execute the focused provider protocol/diagnostic tests in a clean local checkout, then continue the trusted MCP approval inbox and exact-scope decision tests.

## Quality-gate record — 2026-12-15 (pending approval capacity accounting)

- Re-inspected the SQLite approval ledger and its existing restart, single-use, expiry and concurrency tests.
- Fixed queue capacity accounting: terminal `approved` and `rejected` records no longer consume the configured *pending* approval limit. Expired rows are still pruned during issue; terminal records remain until expiry, preserving the current ledger's behavior.
- Added a regression test proving terminal records do not block new pending requests, while a genuinely pending request still enforces the limit.
- Commits: `1afa2a55afa3430e84b31ca52010d91506e2af88` (implementation), `f77675ed5baff744536da0de463cff74742ed71d` (initial test), `ccd379dc112c49d513abfd0d72aaeedc11a3ff40` (corrected test assertions).
- Verification: fetched the committed implementation and test back from GitHub; confirmed the SQL filters `status='pending'` and the regression covers both capacity-full and freed-capacity cases. Pytest, Ruff, mypy, security scans and application smoke tests were not run; this session has no local checkout/runtime. No automated pass is claimed.
- Alternatives: count every unexpired row (rejected: terminal decisions are not pending); delete terminal rows immediately (deferred: would discard useful ledger evidence); count only pending rows and retain terminal rows until expiry (selected).
- Failure/recovery: transaction remains `BEGIN IMMEDIATE`, so concurrent issuers serialize around the capacity check and insert. The configured limit now bounds pending work rather than all recently decided work. A separate retention/audit policy is still needed before building the human inbox.
- Benchmark impact: none measured. This fixes queue availability under normal approval churn; no model task-success or token-efficiency gain is claimed.
- Remaining risks: no authenticated inbox, session/CSRF boundary, durable human-readable redacted review records or dispatch-time human decision API. Runtime concurrency tests and the full local quality gate remain outstanding. No GitHub MCP server credentials are configured.
- Next: implement review metadata and authenticated operator session as one cohesive security boundary; do not expose approve/reject or invocation HTTP routes before its negative tests pass. No hosted CI or curriculum/prototype changes.


## Quality-gate record — 2026-12-15 (local operator session security contract)

- Re-inspected the current FastAPI composition, MCP host, SQLite approval ledger, MCP policy/host tests, and accepted ADR-0005. The host already has exact-argument/catalog-bound one-time tickets and durable ticket consumption, but the web app has no authenticated operator identity or safe, durable display record. Exposing approval routes now would create a local confused-deputy path.
- Added `docs/adr/0006-local-operator-bootstrap.md` defining the implementation contract for explicit terminal bootstrap, Argon2id password storage, opaque server-side sessions, HttpOnly/SameSite cookies, CSRF, exact Origin/Host checks, session rotation/revocation, auth/grant separation and fail-closed behavior. It intentionally does not enable an inbox or decision route.
- Compared four approaches: loopback-only (rejected), static shared key (rejected as primary flow), terminal bootstrap plus server-side session (selected), external identity provider (deferred for local-first deployment).
- Failure cases specified: bootstrap replay/races, CSRF and hostile Host/Origin, session fixation/theft/revocation, concurrent approvals, restart, database failure, secret leakage and malicious MCP metadata. Ten concrete acceptance tests are now specified before enabling the inbox.
- Commit: `f75aeae938abc21a330dd642e51e34d9d57724e8` (ADR-0006).
- Verification: fetched the new ADR back from GitHub and confirmed its content. **No local checkout/runtime is available in this run; no code was changed, and pytest, Ruff, mypy, security/dependency scans, smoke tests or benchmark runs were not executed. No automated pass is claimed.** No feature is marked implemented by this documentation change.
- Alternatives/trade-off: external IdP would be stronger for multi-user network deployments but introduces outbound identity dependencies; the selected terminal bootstrap fits a single local operator and still does not make local host compromise safe.
- Benchmark impact: none measured. This is a prerequisite security boundary, not a coding-agent quality result.
- Remaining risks: no operator session implementation, durable redacted approval summary, inbox UI or decision routes; no end-to-end two-server MCP acceptance run; provider runtime contracts and fixed benchmark baselines remain unexecuted. No GitHub MCP server credentials are configured.
- Next milestone: implement and test bootstrap/session primitives (including negative CSRF/Origin/session-replay tests) without exposing approval endpoints; then add durable redacted review records and only later the authenticated inbox. Preserve local-only default and keep all consequential actions disabled until end-to-end gates pass.
- No hosted CI changes; curriculum and `workflow-platform/` prototype remain untouched; no production-readiness claim.


## Quality-gate record — 2026-12-15 (diagnostic inline credential redaction)

- Inspected the provider capability contract, diagnostic serializer, existing redaction tests and current MCP approval boundary before editing.
- Added bounded inline-format redaction for common GitHub classic/fine-grained tokens, GitLab personal tokens, AWS access-key IDs, Slack-style tokens, long `sk-` credentials and PEM private-key blocks. The existing field-name and key/value redaction remains in place. Short non-secret `sk-` identifiers are deliberately retained.
- Added parameterized regression tests for all formats and the short-identifier false-positive boundary.
- Commits: `391f003c27ac3d89276c708c72971669b3ef92f4` (initial redactor), `944de40f4fb5bf50f39c8299b6d7bf45c7af5c6f` (tests), `a25104e777e63cc49fe6481e3deec439b636d364` (regex boundary correction), `71a2484567f8eda8ea8af80998c2d72da5191f3b` (apply patterns in serializer).
- Verification: fetched the final source and test files back from GitHub and reviewed the serialized path. **No local checkout/runtime is available; pytest, Ruff, mypy, security/dependency scans, clean install and application smoke tests were not run. No automated pass is claimed.** GitHub write acceptance is not a test result.
- Alternatives: field-name-only redaction (rejected: secrets in generic error strings escape); redact every long opaque string (rejected: destroys useful diagnostic identifiers); bounded format-specific patterns plus existing key-name handling (selected). This is defense-in-depth, not a comprehensive secret scanner.
- Failure analysis: PEM blocks are redacted before return; traversal and string limits remain bounded. Novel/encoded tokens, secrets split across fields, and unrecognized provider formats may still evade detection. Diagnostic producers must still never attach prompts, request headers, environment dumps or raw tool payloads.
- Benchmark impact: none measured; this improves privacy hygiene only and does not demonstrate model task-success or token-cost gains.
- Remaining risks: authenticated local operator bootstrap/session and CSRF-protected approval inbox remain the next MCP security gate; browser decision/invocation routes stay disabled. Provider runtime protocol contracts, two-server MCP acceptance execution, benchmark runner/fixtures/baselines, coding sandbox and VS Code extension remain incomplete. No GitHub MCP server credentials are configured.
- No hosted CI changes; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.
- Next milestone: implement and negatively test terminal-bootstrap operator sessions and CSRF/Origin enforcement before exposing any approval decision route. Then run provider/MCP acceptance suites in a clean local checkout.

- Follow-up source review corrected regex escaping for AWS and Slack token boundaries; final source commit: `ebb185490d031eaaf25ca87a32ab06762dadebb0`. The GitHub read-back confirms the patterns are active. Automated tests remain unexecuted.


## Quality-gate record — 2026-12-15 (diagnostic inline-secret redaction regression)

- Re-inspected the provider-neutral capability contract and diagnostic serializer. The redaction module defined format-specific credential patterns and a PEM private-key matcher, but its string serializer only applied bearer and key/value patterns; inline token patterns and PEM matching were not actually invoked. This contradicted the previous status claim and left a real diagnostic data-leak path.
- Fixed the serializer to redact PEM blocks first, then bearer/key-value credentials, then common inline GitHub/GitLab/AWS/Slack/API-token formats. The same bounded recursive traversal applies these protections inside nested lists and generic message fields.
- Added regression coverage for a multiline PEM block and an inline GitHub credential nested in an event list. Existing parameterized tests cover the other supported formats and the short-identifier false-positive boundary.
- Commits: `6ecc4738c4907b51775a929f7d6ca2c72efc6ca0` (implementation), `7653202bf69062827793561b33bf154a15f002f4` (regression tests).
- Verification: GitHub accepted both file updates and read-back is still required. This run has no checked-out repository/runtime; pytest, Ruff, mypy, secret/dependency scans and application smoke tests were NOT run. No automated pass is claimed.
- Alternatives: (1) remove generic error strings entirely (over-redacts useful diagnostics); (2) rely only on sensitive field names (misses credentials embedded in provider messages); (3) apply bounded format-specific patterns to all serialized strings (selected). The selected approach preserves most diagnostic context while reducing known credential leakage.
- Adversarial/failure review: nested untrusted tool/provider errors are covered by the shared traversal budget; malformed non-string metadata remains represented safely. Unknown credential formats, encoded/split tokens and secrets embedded in binary payloads remain out of scope; producers must not attach raw headers, prompts, environment dumps or full tool payloads.
- Benchmark impact: no task-success, token-cost or latency result measured. This closes a privacy regression in diagnostic output only.
- Remaining risks: provider runtime contract tests and quality gate remain unexecuted; authenticated MCP operator approval inbox, two-server acceptance execution, repository sandbox and VS Code extension remain incomplete. No GitHub MCP server or credentials are configured.
- Next milestone: run focused provider/diagnostic tests and full quality gate in a clean local checkout; continue authenticated operator-session and approval-boundary work without exposing decision routes prematurely.
- No hosted CI changes; curriculum and `workflow-platform/` prototype remain untouched; no production-readiness claim.


## Quality-gate record — 2026-12-15 (MCP 2026 Streamable HTTP compatibility)

- Re-inspected the existing SDK compatibility decision and current official MCP transport specification. The 2026-07-28 revision removes protocol-level sessions and standalone GET streaming, requires per-request metadata headers, and defines request-scoped SSE cancellation.
- Updated `docs/MCP_PROTOCOL_COMPATIBILITY.md` with modern/legacy behavioral differences and eight explicit transport contract cases, including malformed SSE, metadata mismatch, modern 400 handling, cancellation and stale-catalog invalidation.
- Compared three strategies: pin only the latest protocol (breaks older servers); hand-roll transport negotiation (duplicates security-sensitive logic); use the official SDK's negotiation with explicit compatibility fixtures and fail-closed host policy (selected).
- Documentation commit: `bc1f5d61fa81b06a47739132c726540a15f9c83d`; read-back confirmed the new section.
- Verification: repository source/doc inspection and GitHub write/read confirmation only. No Python runtime, pytest, Ruff, mypy, protocol fixture, security scan, package install or app smoke test ran. No automated pass is claimed.
- Benchmark impact: none measured. This is an interoperability test-plan improvement, not a model or agent quality result.
- Remaining risks: SDK transport behavior still needs modern and legacy HTTP fixtures; the current mock is stdio only. No GitHub MCP server or credentials are configured. Authenticated approval inbox, coding sandbox, provider runtime contract execution, benchmark runner and VS Code extension remain incomplete.
- No hosted CI changes; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.
- Next milestone: add a credential-free Streamable HTTP fixture implementing modern stateless JSON and SSE responses plus a legacy handshake fixture; execute transport, provider contract and existing MCP security suites in a clean local checkout.


## Quality-gate record — 2026-12-16 (conservative context-limit probe)

- Re-inspected the Ollama capability mapper and its focused tests. The mapper previously selected the maximum when multiple architecture metadata keys reported a context length. For a model with differing text/vision or architecture limits, this could overstate the safe context budget and encourage truncation.
- Changed the profile to publish a context limit only when all valid reported values agree; conflicting values now remain unknown (null). Added a regression test with conflicting 32,768 and 8,192 values.
- Commits: implementation 1814b29a40f874056336b560b38354ba83c90a18; regression test 528cd08bd9f179dc9d7e289646cd854731407501.
- Verification: GitHub accepted both updates. Read-back and local test execution were not available in this run. pytest, Ruff, mypy, security/dependency scans, install and application smoke tests were not run; no automated pass is claimed. No benchmark was run.
- Alternatives: use the maximum (rejected: unsafe overstatement); use the minimum (rejected: may silently underutilize a known model while concealing inconsistent metadata); return unknown on disagreement (selected: safe and explicit until a provider-specific resolution rule is proven).
- Failure/recovery: a conflicting probe does not block chat; it withholds the context limit so the caller must use a conservative configured budget. It does not imply any runtime tool-calling or streaming capability.
- Benchmark impact: none measured. This is a provider-context safety correction, not a task-success or token-efficiency result.
- Remaining risks: the full provider protocol contract suite and modern/legacy Streamable HTTP fixtures remain unexecuted; authenticated MCP approval inbox, two-server end-to-end acceptance run, coding sandbox and VS Code extension remain incomplete. No GitHub MCP server credentials are configured.
- No hosted CI changes; curriculum and workflow-platform prototype remain untouched; no production-readiness claim.
- Next milestone: add and execute credential-free modern/legacy Streamable HTTP SDK fixtures, then run the provider contract and MCP security suites in a clean checkout.

## Quality-gate record — 2026-12-16 (MCP invocation argument budget)

- Re-inspected the MCP host, catalog limits and invocation tests. Server results were bounded, but serialized caller arguments had no aggregate byte budget before schema validation and approval processing.
- Added configurable `max_argument_bytes` to `MCPHost`, default 256,000 UTF-8 bytes. Strict JSON serialization and byte-counting now precede catalog validation, approval-ticket issuance and transport dispatch. Oversized and non-JSON inputs fail closed.
- Added regressions for oversized arguments and invalid zero configuration. Updated README.
- Commits: implementation `16bc064d698444011cd792b40a4cd95c1e84f4d5`; tests `6b368e3d85ecc88fbd45577d1cadb09e4134d9cb`; README `202987c79bcc786f1170e65859816a4278b07a78`.
- Alternatives: rely on JSON Schema alone (rejected: validation itself can consume resources); truncate (rejected: silently mutates requested operation); reject a bounded serialized payload before validation (selected). This does not replace ingress/transport body limits.
- Verification: GitHub accepted the updates. Local pytest, Ruff, mypy, security scan and app smoke test were not run. No automated pass is claimed. Benchmark impact not measured.
- Remaining risks: serialization allocates its representation before the byte check; API ingress limits and transport limits remain required. Full MCP two-server acceptance, modern/legacy HTTP conformance, provider runtime contracts, coding sandbox and VS Code extension remain incomplete.
- Next milestone: add ingress-level body limits and concurrency tests for oversized invocations, then run MCP host/manager security tests in a local checkout.
- No hosted CI changes; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.
- Follow-up compatibility review kept the new optional constructor parameter at the end of the signature so existing positional calls to `MCPHost(catalog, max_result_bytes, approval_ttl_seconds, approval_store)` retain their meaning. Commit `4e4d1b5fedd625664ee020b7bd6d7d6c8c27cc53`; final source read-back verified.

## Quality-gate record — 2026-12-16 (bounded-depth MCP argument parsing)

- Re-inspected the current MCP host, host regression tests and product status. The host already caps serialized argument bytes and snapshots arguments before approval; however, deeply nested caller-supplied JSON could raise an unnormalized RecursionError during serialization/parsing.
- Hardened the invocation boundary to convert serialization recursion failures into a stable ValueError and explicitly fail closed if JSON parsing exceeds parser recursion limits. Added a regression test with 2,000 nested arrays and asserted the transport is never called.
- Alternatives: only byte limits (insufficient because a small deeply nested payload can exhaust recursion); silently flatten/truncate (unsafe because it changes tool semantics); explicit parser-depth enforcement with rejection (selected; no mutation of requested arguments).
- GitHub writes are sequential because update_file requires the latest blob SHA. Pytest, Ruff, mypy, package install, security scans and application smoke tests are not available through this connector session and are NOT RUN. No test pass is claimed.
- Benchmark impact: none measured; this is an adversarial-input regression, not a coding-agent benchmark result.
- Remaining risk: Python JSON serialization allocates before the byte cap is checked; ingress request-body limits and bounded concurrency are still required. This guard is not a substitute for process isolation.
- Next milestone: add request-body and concurrent invocation bounds at the API boundary, then run the MCP host tests in a clean local checkout.
- No hosted CI, curriculum or prototype changes. No production-readiness claim.

## Quality-gate record — 2026-12-16 (stdio argument-vector cardinality)

- Re-inspected the MCP SDK adapter, existing stdio lifecycle fixture and timeout/reconnect tests. The repository already had a separate real stdio timeout test and reconnect test; no duplicate timeout fixture was needed.
- Found a resource-boundary gap: the aggregate argument-byte limit still allowed a very large tuple of empty strings, and the dataclass type annotation alone did not prevent mutable list input.
- Added a 128-argument maximum and required an immutable tuple before SDK subprocess parameter construction. Retained the existing 32 KiB aggregate byte cap and argument character checks. Added negative tests for 129 empty arguments and list-valued arguments.
- Alternatives: byte limit alone (rejected: empty-argument cardinality bypass); silently tuple-convert mutable inputs (rejected: configuration should be immutable and explicit); reject mutable inputs and cap count plus bytes (selected).
- Commits: implementation `3c634323913710951e11dd910f048ee1db1e596e`; tests `61180ecd7840e81ff8d6145e56449c0d25d902b3`; reverted an unnecessary unused fixture extension in `16a975afa1e2bd86f6bc4de29fb49472a34a7d7d`.
- Verification: GitHub writes succeeded. Runtime pytest, Ruff, mypy, package install and smoke tests were not run because this session has no local checkout/runtime. No test pass is claimed.
- Failure/security considerations: this bounds argument count and serialized bytes but does not impose an OS-level process resource limit; executable allowlisting and workspace scoping remain necessary. The test is a negative configuration test, not a process-launch benchmark.
- Benchmark impact: none measured. This is an MCP subprocess configuration hardening change.
- Next: audit registry-to-SDK configuration normalization so persisted JSON cannot bypass immutable/type checks; add a registry integration test that rejects malformed args before process launch. Then run the focused SDK/registry suite in a local checkout.
- No hosted CI added. Curriculum and workflow-platform prototype untouched. No production-readiness claim.

- Verification correction: the first source update in this session added the limit constant but its block replacement did not land; read-back caught the mismatch before reporting completion. A follow-up source commit `42b584ee42da8534086c229eed1cd7e5094b26fd` now enforces the tuple guard, 128-item limit and 32 KiB aggregate limit. Treat the earlier implementation commit as incomplete; the follow-up is authoritative. This is why post-write read-back is part of the quality gate.

## Quality-gate record — 2026-12-16 (approval expiry/lock-wait regression)

- Re-inspected the SQLite approval ledger and its transition tests. The implementation already performs a second expiry check after acquiring `BEGIN IMMEDIATE`; that concurrency invariant lacked a deterministic regression test.
- Added `test_issue_rechecks_expiry_after_waiting_for_write_lock`. It advances a controlled clock between the fast preflight and the in-transaction check, then asserts that the expired ticket is not inserted.
- Alternatives: timing/sleep-based concurrency test (rejected as flaky); invasive SQLite lock orchestration (unnecessary for this narrow invariant); deterministic clock advancement across the two checks (selected).
- Commit: `93d59a7ea0d64c73a24381e5792dee61610c9f4b`.
- Verification: source and test read-back are pending. This connector cannot run Python, pytest, Ruff or mypy; no test pass is claimed. No local install or app smoke test was run.
- Security/recovery impact: prevents an approval ticket that expires while waiting for the SQLite write lock from entering the pending queue. Existing single-use and digest-binding behavior is unchanged. This test does not replace multi-process stress testing.
- Benchmark impact: none measured; this is an approval-ledger correctness regression test.
- Next: run the focused approval-store and concurrency tests from a clean local checkout; continue authenticated approval-inbox work only after identity/CSRF and durable redacted review-record gates are met.
- No hosted CI added. Curriculum and `workflow-platform/` remain untouched; no production-readiness claim.


## Quality-gate record — 2026-12-16 (approval epoch range boundary)

- Re-inspected the approval-review validator, JSON Schema and tests. The previous overflow hardening avoided converting arbitrarily large integers to float, but the regression test incorrectly accepted a pair of enormous timestamps when their difference was within the 15-minute lifetime. Numeric finiteness alone is insufficient: these values are not meaningful Unix epoch seconds and can break downstream date/rendering code.
- Added a shared semantic upper bound of 253402300799 (9999-12-31T23:59:59 UTC) and non-negative Unix epoch checks; mirrored the bounds in the versioned JSON Schema. Replaced the erroneous large-integer acceptance test with rejection tests for both fields, added negative-epoch cases, and added the maximum-boundary acceptance case.
- Alternatives: arbitrary-size integer acceptance (rejected: downstream conversion hazard); machine float maximum (rejected: not a meaningful timestamp); Unix epoch range through year 9999 (selected and schema-enforced).
- Commits: validator `54be605f2656453a12a555f55b4a40500b58e28d`; schema `b9b249f96de8784e460d4326c2880e5174c9b672`; tests `ba8a08f57c39c84591e69cb6bf7303c544da84b4`.
- Verification: GitHub accepted all three sequential updates. Local pytest, Ruff, mypy, package install and app smoke tests were NOT run; this session has no local checkout/runtime. Final read-back is being performed; no automated pass is claimed.
- Security/recovery: timestamps outside 1970–9999 now fail before review display/persistence; JSON Schema and semantic validation agree. The fix does not establish operator identity, CSRF protection or approval dispatch authority.
- Benchmark impact: none measured; approval metadata correctness only.
- Remaining risks: authenticated operator inbox/CSRF, durable redacted review records, concurrent/replay tests, modern/legacy MCP transport execution, provider contracts and coding-agent benchmark runner remain outstanding. Browser-facing consequential invocation must remain disabled.
- No hosted CI added. Curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.


## Quality-gate record — 2026-12-16 (durable approval-store epoch bounds)

- Re-inspected the durable SQLite approval ledger and its regression suite. The review-metadata validator already constrained timestamps to Unix seconds in 1970–9999, but the durable store only checked float finiteness. Huge Python integers could pass that check and then fail at SQLite binding; negative epochs were also accepted by issue/transition methods.
- Added one shared epoch validator for issue, approve, reject and consume. It rejects booleans/non-numeric values, non-finite floats, negative epochs and values beyond 253402300799 before database work.
- Added eight parameterized regression cases: issue rejects negative and 10**400 epochs without inserting; approve/reject/consume reject both values.
- Commits: implementation d1fd45a3693b2d0170bed52bb647275c319ca730, class-declaration cleanup 680f5068d88ce589b9dfe266c61358a0b281cfb3, tests 7a93df003b7782301a8feb3552d92c8af0fea677.
- Alternatives: catch SQLite OverflowError after binding (rejected: late and leaks storage-specific behavior); coerce integers to float (rejected: precision loss); enforce the same semantic Unix epoch range before any database operation (selected).
- Verification: GitHub accepted writes; final source/test read-back is being checked. No local checkout/runtime is available, so pytest, Ruff, mypy, security scan and app smoke test were NOT run. No automated pass is claimed.
- Security/recovery: malformed epochs fail closed before SQLite transactions; ticket hashing, single-use state transitions and expiry lock recheck remain unchanged. This does not provide operator identity, CSRF protection or an approval inbox.
- Benchmark impact: none measured; this is a durable authorization-state correctness fix, not a coding-agent benchmark result.
- Remaining risks: authenticated operator session/CSRF, durable redacted review records, concurrent/replay UI tests, two-server MCP acceptance execution, provider runtime contracts, benchmark runner and coding sandbox remain incomplete. Browser-facing consequential invocation stays disabled.
- No hosted CI added; curriculum and workflow-platform prototype untouched; no production-readiness claim.

- Read-back correction: the first refactor had updated `approve` but left the same legacy finiteness guard in `reject` and `consume`. The final source commit `902d0e16aa9d0eab9b6efdc00d150806933d875b` applies the shared epoch validator to all three transitions. Final source read-back confirms three transition calls and zero remaining legacy `math.isfinite(now)` checks. Automated execution remains pending.

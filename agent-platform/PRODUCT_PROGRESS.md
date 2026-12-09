# Product implementation progress

Branch: `agent-platform/local-first-mvp`

## Current release

- [x] Local-first FastAPI application and browser UI
- [x] Ollama/OpenAI-compatible model adapter
- [x] Local-only model endpoint host allowlist (default fail-closed profile)
- [x] Workspace-scoped list/read/search tools
- [x] Workspace research and document drafting workflows
- [x] SQLite task/event history and Markdown artifacts
- [x] Docker Compose and native Python launch paths
- [x] Live task progress via Server-Sent Events
- [x] Durable queue, bounded retry, cooperative cancellation and startup recovery
- [x] Offline demo checkpoint claims and recovery
- [x] Manual standard-library end-to-end smoke script for the offline demo path
- [x] Setup, API, troubleshooting, safety boundaries and manual verification instructions
- [ ] Dependency lockfile and broader installation reproducibility
- [ ] External evidence-backed research with citation validation
- [ ] Sandboxed software engineering workflow and review
- [x] Persistent action-bound approval records and task-scoped API\n- [x] Dashboard approval inspection and approve/reject controls (decision records only; no action execution)\n- [ ] Authenticated operators, secure settings/credential management and approval-to-executor integration
- [ ] Browser and data-analysis workflows

## Latest privacy hardening

- [x] Default `PRIVACY_PROFILE=local-only` validates the model endpoint host before any request.
- [x] Default allowlist supports loopback, the Compose service hostname `ollama`, and `host.docker.internal`.
- [x] Reject embedded URL credentials and non-HTTP(S) schemes.
- [x] Added six regression tests covering loopback, Compose host, remote-host denial, explicit non-local profile, URL credentials and invalid schemes.
- [ ] Runtime execution of the new tests remains pending; no CI checks are enabled.

## Security and design cases considered

1. Accidental cloud endpoint in environment configuration: fail closed before prompts or workspace excerpts are transmitted.
2. Docker Compose service discovery: permit the named local service without allowing arbitrary public hostnames.
3. Explicit remote endpoint selection: allow only after the operator changes the privacy profile; this is not an implicit fallback.

A host allowlist is a useful configuration guard but not a complete network sandbox. DNS rebinding and compromised local services require OS/container egress controls. A separate cloud adapter, credential vault and per-task egress approval are still planned. A deterministic endpoint policy was chosen over model-based routing because privacy enforcement must not depend on model behavior.

## Provider error redaction

- [x] Provider transport failures no longer echo raw HTTP client exception text into API-facing error messages.
- [x] Added asynchronous regression tests for model-list and chat transport failures containing a sentinel query secret and internal hostname.
- [ ] Runtime execution remains pending.

Three cases considered: failed model discovery, failed inference, and endpoint URLs containing sensitive query values. Generic public errors reduce accidental disclosure; chained exceptions remain useful only in protected local logs.

## Verification discipline

Repository files and commits are verified through GitHub. Unit tests, Docker startup, browser execution, model inference and offline end-to-end smoke tests have not been run in this session because no runnable local checkout/runtime was available. The new tests are committed for manual execution. There are deliberately no GitHub Actions workflows or required CI status checks.


## API-visible workflow failure redaction

- [x] Failed workflow records and SSE events now use a generic public error instead of persisting raw exception text.
- [x] Added a regression test with a sentinel secret and internal hostname in the simulated exception.
- [ ] Runtime execution remains pending.

Three cases considered: endpoint credentials in transport exceptions, local filesystem paths in tool failures, and untrusted content accidentally included in exception messages. Since task detail and event APIs expose persisted strings, redaction must happen before database writes—not only at the HTTP response layer. Protected server-side diagnostic logging is still needed for actionable debugging; it is not yet implemented.

## Retry and offline-demo error redaction

- [x] Worker retry finalization stores a generic public error rather than caller-supplied exception text.
- [x] Offline demo failures no longer persist raw exception messages in task records, events, or failed checkpoint metadata.
- [x] Added regression tests for retry persistence and offline-demo task/event redaction.
- [ ] Runtime execution remains pending.

Three failure paths considered: a model transport error reaching retry finalization, an offline workspace read/write error reaching demo finalization, and an exception containing an endpoint secret or local hostname. The database is the trust boundary because task history and event streams expose persisted values. Raw exception logging remains a separate protected-logging requirement; this patch intentionally favors privacy over diagnostic detail.


## Retry finalization correctness fix

- [x] Fixed an undefined-variable defect in `fail_or_retry`: the sanitized error value is now assigned directly before the task update.
- [x] Extended regression coverage for both retry scheduling and terminal failure, asserting that exception URLs and sentinel secrets never enter task records or events.
- [ ] Runtime execution remains pending in this repository-only session.

The defect affected two paths: a transient failure scheduled for retry and a final failure after the attempt limit. Both now persist the same safe public message; detailed exception text is deliberately not stored. A worker-level regression should also verify that retry finalization itself cannot crash while handling an exception.


## Bounded model tool-output budget

- [x] Added UTF-8 byte-bounded JSON serialization for tool results before they are appended to model context.
- [x] Oversized results are represented as valid JSON with an explicit `truncated` marker, original byte count, and bounded preview.
- [x] Added tests for preserved small results, oversized results, multibyte text, and minimum-limit handling.
- [ ] Runtime execution remains pending; no CI checks are enabled.

Three cases considered: a large file read exhausting context, Unicode content exceeding a byte budget despite a short character count, and malformed/truncated tool output confusing the next model turn. Truncation is performed after JSON serialization and the wrapper is re-encoded until it fits the configured UTF-8 byte limit. This bounds each tool response, not total conversation context; total context budgeting and provider-specific token accounting remain future work. The single-agent loop remains preferable until evaluations show a supervisor improves reliability.


## Local model proxy isolation

- [x] Model-list and inference HTTP clients disable environment-derived proxy configuration with `trust_env=False`.
- [x] Regression tests assert that both request paths do not inherit ambient proxy settings.
- [ ] Runtime execution remains pending; no CI checks are enabled.

Three cases considered: a developer machine with corporate proxy variables, a container inheriting proxy environment settings, and a future deployment where a proxy is configured globally. In local-only mode, ambient proxy configuration must not silently redirect prompt traffic. This is defense-in-depth alongside endpoint host validation, not a network sandbox: operating-system/container egress policy is still needed to guarantee isolation from compromised local services or DNS-level attacks.


## External research vertical slice — first delivery

- [x] Added a real HTTPS source-fetch adapter with exact operator-configured hostname allowlisting.
- [x] Revalidate every redirect target and cap redirect count.
- [x] Reject URL credentials, non-default ports, unsupported schemes, and DNS answers that are not globally routable.
- [x] Disable environment proxy inheritance, cap response bytes and request timeout, and accept only HTML/plain text.
- [x] Extract readable page text and retain URL, title, byte count, SHA-256 digest, and an explicit untrusted-content marker.
- [x] Exposed the fetch capability through strict model tool argument validation and added the `external_research` task workflow.
- [x] Added policy regression tests for HTTPS, URL credentials, exact allowlisting, port restrictions and private DNS.
- [ ] Runtime tests, end-to-end fetch, and citation precision evaluation not yet run.
- [x] Deterministic exact-URL citation-link validator and per-report retrieved-source registry implemented.\n- [ ] Persistent cross-task source registry and claim-to-evidence-span entailment validation remain planned.

Three design cases considered: a redirect to an unapproved host (rejected at each hop), a permitted hostname resolving to a private address (rejected), and an oversized or slow response (bounded by byte and time limits). The exact-host allowlist is deliberately opt-in and empty by default. DNS validation and the subsequent HTTP connection are separate operations, so DNS rebinding is not fully eliminated; OS/container egress restrictions are still required. Retrieved page content is always untrusted. The current workflow can ask the model to cite fetched sources, but does not yet independently prove each claim against a source span.


## External research citation integrity — second delivery

- [x] Added deterministic report citation validation against the exact URLs retrieved during the current task.
- [x] Remove model-generated Markdown citation links whose targets were not fetched.
- [x] Append a retrieved-source registry with titles and SHA-256 content digests.
- [x] Explicitly distinguish URL retrieval verification from claim-entailment verification.
- [x] Added regression tests for invented links and empty source sets.
- [ ] Runtime tests and end-to-end citation evaluation remain pending.

Three cases considered: a model invents a plausible source URL (link removed), a valid fetched source is cited (link retained and included in the source registry), and no source retrieval succeeds (report explicitly says no citations were verified). This deterministic validator does not prove that a cited page supports the adjacent claim; claim-to-span entailment scoring remains a separate planned evaluation and must not be represented as completed.


## Untrusted research metadata hardening

- [x] Escape retrieved page titles before inserting them into Markdown source registries.
- [x] Percent-encode parentheses in report source-link destinations.
- [x] Reject whitespace and control characters in URLs before retrieval.
- [x] Add regression tests for hostile source titles and malformed URLs.
- [ ] Runtime test execution and external retrieval smoke tests remain pending.

Three cases considered: a hostile page title attempting to inject a Markdown link, a legitimate URL containing parentheses, and a URL containing whitespace/control characters. Retrieved metadata is untrusted just like page body text; report rendering must escape it independently of the network allowlist.


## Research retrieval boundary regression coverage — follow-up

- [x] Added a mocked redirect test asserting that the redirect destination is revalidated before a subsequent request.
- [x] Added a streamed-response test asserting that the byte budget rejects an over-limit chunk rather than returning a partial document as complete.
- [ ] Test execution and live HTTP retrieval remain unverified in this repository-only session.

Three failure cases considered: an approved source redirects to an unapproved destination; a server omits or lies about Content-Length and streams beyond the byte budget; and a response ends exactly at the configured budget. The implementation streams and counts actual bytes, so Content-Length is not trusted. Redirect validation remains per-hop. Residual DNS time-of-check/time-of-use risk remains because the HTTP client performs its own resolution; enforce outbound network policy outside the process for strong isolation.


## Model tool-call batch budget

- [x] Added a configurable per-response model tool-call limit (default 4, hard maximum 8).
- [x] Reject an oversized or malformed tool-call batch before dispatching any tool from that response.
- [x] Added four regression tests for exact-limit acceptance, oversized-batch rejection, non-list payloads and non-object entries.
- [ ] Runtime execution remains pending; no CI checks are enabled.

Three cases considered: a model emits many parallel read requests and creates excessive local work; a malformed provider response mixes objects and strings; and a valid response uses exactly the configured budget. The batch is rejected as a whole rather than partially executed, avoiding ambiguous partial side effects if a future adapter gains write capabilities. The current tools are read-only, but the same policy remains useful as adapters expand. This limit is per model response; the existing MAX_TOOL_ROUNDS separately bounds the number of model/tool cycles.


## Aggregate tool execution budget

- [x] Added a per-task aggregate tool-call ceiling in addition to the existing per-response batch cap.
- [x] The workflow rejects an entire batch before dispatch if it would exceed the remaining task budget.
- [x] Added tests for remaining-capacity acceptance, over-budget rejection, and invalid counters.
- [ ] Runtime execution remains pending.

Three cases considered: repeated small batches exhausting a task, a final batch that only partially fits (rejected atomically), and malformed internal counters. This is a deterministic guard independent of model behavior. It does not replace task timeouts, cancellation checks, per-tool limits, or approval gates for future consequential actions.


## Durable aggregate tool-call budget (2026-12-08)

- [x] Added a migrated SQLite task counter (tool_calls_used).
- [x] Added atomic all-or-nothing budget reservations before tool dispatch.
- [x] Reservations persist across worker retries and application restarts.
- [x] Added focused tests for retry persistence, all-or-nothing rejection, invalid reservations and unknown tasks.
- [ ] Runtime execution remains pending because this session could not resolve github.com for a local checkout.

Design cases: repeated batches across retries cannot reset the counter; an oversized batch is rejected without partial reservation; a crash after reservation conservatively consumes the reservation to prevent duplicate replay. The trade-off is that a crash can charge calls that were not actually dispatched. This is intentional fail-closed accounting; a future per-call ledger can distinguish reserved, started and completed calls without releasing uncertain reservations.


## Persistent tool-budget concurrency and migration coverage

- [x] Added a multi-threaded regression test that races eight independent reservations against a limit of three and asserts exactly three succeed.
- [x] Added a legacy-schema migration test that verifies existing task data survives addition of the durable tool-call counter.
- [ ] Runtime execution remains pending; these tests are committed, not yet demonstrated passing.

The concurrency test targets SQLite write-transaction serialization; the migration test targets upgrades from a pre-budget tasks table. These are distinct failure modes from ordinary sequential budget tests. The current budget intentionally counts reservations rather than confirmed dispatches, so crashes can conservatively consume unused capacity.


## Durable per-call execution ledger

- [x] Persist each tool call before dispatch with task, round, batch index, tool name, and provider call reference.
- [x] Bind retry identity to a SHA-256 digest of canonical tool arguments; changed arguments cannot reuse an existing execution slot.
- [x] Record reserved, started, succeeded, failed, and interrupted states with timestamps and bounded result-byte metadata.
- [x] On startup recovery, mark started-but-unfinished calls interrupted instead of silently replaying them.
- [x] Expose sanitized execution records through `GET /api/tasks/{id}/tool-executions`; raw arguments and provider call IDs are not returned.
- [x] Add focused tests for lifecycle transitions, recovery, and argument-identity mismatch.
- [ ] Runtime test execution, concurrent worker stress and end-to-end UI inspection remain pending.

Three failure cases considered: a worker dies after dispatch begins (mark outcome uncertain and do not replay), a retry proposes different arguments at the same logical position (reject identity mismatch), and an observer inspects execution history (omit raw arguments and provider call IDs). This ledger improves auditability but cannot prove whether an external side effect completed when a process dies after sending a request. Any future write-capable adapter must implement approval and adapter-level idempotency; the current built-in tools remain read-only.


## Dashboard tool execution visibility

- [x] Added a per-task tool execution ledger panel to the dashboard.
- [x] Displays tool name, round/call index, lifecycle status, timestamps, result byte count and sanitized error code.
- [x] Refreshes ledger records when progress events arrive and when a task is selected.
- [x] Keeps raw arguments, provider call IDs, and execution capabilities out of the UI.
- [ ] Browser end-to-end test and runtime smoke test remain pending.

Three cases considered: a task with no tool calls (clear empty state), an operation that becomes interrupted after restart (visible terminal state), and a task whose tool calls progress while selected (event-driven refresh). The UI consumes the existing inspection API rather than creating a second persistence path; this keeps the database as the source of truth and avoids exposing execution credentials.

## Recovery safety for uncertain tool outcomes

- [x] Startup recovery now distinguishes tasks interrupted before tool dispatch from tasks with a started tool execution.
- [x] Tasks with uncertain started-call outcomes are marked for inspection instead of automatically requeued from the beginning.
- [x] Added regression tests for both safe pre-dispatch requeue and uncertain post-dispatch non-replay.
- [ ] Operator reconciliation/resume UI remains planned; no external side effect is automatically retried.


## Retry safety after tool dispatch

- [x] Worker finalization now retries only failures that occur before any tool execution leaves the reserved state.
- [x] Any started, succeeded, failed, or interrupted tool execution prevents automatic whole-task replay.
- [x] Added regression tests for pre-dispatch retry eligibility and post-dispatch terminal failure.
- [ ] Runtime execution remains pending; no CI checks are enabled.

Three cases considered: provider failure before tools (bounded retry remains available), a tool error after dispatch (terminal inspection avoids possible duplicate effects), and timeout/process interruption during a tool (uncertain state is not replayed). This deliberately trades some retry availability for at-most-once dispatch behavior at the worker level; it does not guarantee exactly-once external effects.


## Retry finalization edge-case coverage (2026-12-08)

- [x] Added regression coverage proving a successful tool call also blocks whole-task retry when a later workflow step fails.
- [x] Added regression coverage proving a recorded cancellation wins over provider retry finalization.
- [ ] Runtime execution remains pending; tests are committed but have not been run in this environment.

Three failure cases considered: a completed operation followed by a later model/workflow failure (do not replay the parent task), cancellation racing with retry finalization (cancellation wins), and a transient provider failure before any tool dispatch (existing bounded retry remains valid). This confirms the intended conservative policy at both sides of the dispatch boundary. It does not provide exactly-once external effects or operator reconciliation.


## Operator reconciliation audit records

- [x] Added a separate SQLite reconciliation table for interrupted tool executions.
- [x] Added immutable decisions: confirmed completed, confirmed not executed, and unresolved.
- [x] Added idempotent same-decision submission and conflict rejection for a different decision.
- [x] Added task-scoped list and record APIs; reconciliation never changes execution state or dispatches/replays work.
- [x] Added five focused regression tests for valid decisions, idempotency, conflicts, non-interrupted calls, and invalid/missing inputs.
- [ ] Runtime tests, API integration tests, and dashboard controls remain unverified/planned.

Three cases considered: operator confirms an operation completed (record only; do not repeat it), confirms it did not execute (record only; a replacement task still requires a separate deliberate action), and cannot determine outcome (record unresolved and preserve the no-replay boundary). A separate audit table was chosen over changing the tool execution status enum because the original lifecycle facts must remain immutable. The API is local single-operator functionality; authentication and multi-user actor attribution remain absent.


## Dashboard operator reconciliation controls (2026-12-08)

- [x] Added an operator reconciliation panel beneath the per-task execution ledger.
- [x] Displays interrupted executions and existing immutable decisions.
- [x] Offers the three supported decisions with a bounded investigation note and a confirmation step.
- [x] Refreshes the panel after task selection, progress events, and successful/failed submissions.
- [x] Clearly states that reconciliation is audit-only and never replays or resumes work.
- [ ] Browser interaction, API integration and runtime smoke tests remain unrun in this repository-only session.

Three cases considered: a task with no interrupted calls (clear empty state), an already reconciled call (decision is read-only in UI), and concurrent/repeated submissions (server-side immutable uniqueness/idempotency remains authoritative; conflicting decisions return HTTP 409). The UI deliberately does not offer a "retry" button because an operator's statement is not proof of external state and must not silently authorize a new operation. Actor attribution remains a fixed local-operator label until authentication and multi-user identity are implemented.


## Action-bound approval record foundation (2026-12-08)

- [x] Added persistent approval requests bound to a canonical JSON payload SHA-256 digest.
- [x] Added bounded expiry (30–3600 seconds), pending/approved/rejected/expired states, and immutable terminal decisions.
- [x] Reject credential-like payload keys and non-JSON values; cap nesting, list sizes, summary and notes.
- [x] Added task-scoped create/list/decision API endpoints and audit events.
- [x] Added five focused regression tests for payload binding, idempotent decisions, conflicting decisions, credential-field rejection and invalid task/expiry.
- [ ] Runtime tests, API integration, UI integration and actual approval-gated adapter execution remain unimplemented/unverified.

Design cases: approval payload modified after review (digest changes; prior approval cannot be reused), request expires while awaiting an operator (listing transitions it to expired), and a payload attempts to smuggle credentials (credential-like keys rejected). Approval is deliberately a record, not an execution capability: no tool adapter consumes an approval yet, and every API response explicitly says no action was executed. Authentication is not present, so the app must remain bound to localhost and must not be exposed to untrusted networks. Next work is to bind a single-use approval to an adapter dispatch that rechecks the exact digest immediately before execution, then add authenticated operator identity and UI controls.


## Operator approval dashboard

- [x] Task detail view lists persistent approval requests, exact payload, digest, expiry and terminal decision metadata.
- [x] Pending requests expose explicit approve/reject controls with a confirmation prompt and optional decision note.
- [x] Refreshes approval state after decisions and progress events.
- [ ] Browser interaction and API integration tests not run; no runnable checkout was available in this automation session.
- [ ] Approval records do not authorize or execute side effects. Authenticated operator identity, exact-digest revalidation at dispatch, atomic one-time consumption and adapter idempotency are required before connecting any consequential executor.

Three cases considered: reviewing a pending request before expiry; reloading a task after a decision; and racing duplicate UI submissions. The database remains authoritative for expiry and immutable decisions, while the UI disables controls during submission and reloads server state. A single deterministic approval panel is preferred over agent-generated approval summaries because the operator must inspect the exact stored payload.


## Approval payload integrity verification

- [x] Re-canonicalize persisted approval payloads and verify SHA-256 before inspection, listing, or decision.
- [x] Fail closed on malformed or modified payloads; approval status remains pending and no action is dispatched.
- [x] Add regression tests for tampering through single-record inspection, task listing, and decision submission.
- [ ] Runtime test execution remains pending; repository-only changes were committed without a runnable checkout.

Three cases considered: accidental database payload corruption, an attempted payload substitution before approval, and tampering discovered while listing task approvals. The digest detects payload changes relative to the stored digest, but cannot protect against an attacker who can modify both columns; filesystem permissions and stronger database integrity controls remain necessary. This feature deliberately strengthens approval records without introducing execution semantics or pretending a recorded approval is an execution capability.


## Approval request resource quota

- [x] Enforced a maximum of 100 approval records per task.
- [x] Quota check and insert execute under SQLite `BEGIN IMMEDIATE`, preventing concurrent requests from exceeding the cap.
- [x] Added regression coverage that fills the quota and verifies the next request is rejected without inserting an extra row.
- [ ] Runtime test execution remains pending.

Three cases considered: repeated submissions against one task, concurrent submissions near the limit, and attempts to bypass the quota by allowing older records to expire. The quota counts all records and is not reset by expiry, keeping list responses predictably bounded. This does not replace global rate limiting, authentication or database storage quotas.


## Approval quota concurrency regression (2026-12-09)

- [x] Added an eight-worker barrier race against a task with four remaining approval slots.
- [x] Assert exactly four submissions succeed and four receive the quota error.
- [x] Assert the final persisted approval count is exactly 100.
- [ ] Runtime execution remains pending; test is committed but not run in this repository-only session.

This test exercises the actual contention window rather than merely checking sequential quota behavior. It covers the near-capacity concurrent case; a lock timeout or unrelated SQLite operational error is deliberately not treated as a quota rejection. SQLite's immediate write transaction remains the serialization mechanism. This does not add global throttling or authenticated operator identity.


## SQLite connection contention hardening (2026-12-09)

- [x] Moved persistent WAL-mode initialization out of the per-connection hot path and into database initialization.
- [x] Added an explicit 15-second SQLite busy timeout to each connection.
- [x] Added a regression test that checks WAL remains enabled across fresh connections and the configured busy timeout is applied.
- [ ] Runtime tests and concurrent stress execution remain pending.

Three cases considered: concurrent approval writers, ordinary read-heavy dashboard traffic, and database startup on an existing file. WAL is a persistent database setting, so repeatedly issuing `PRAGMA journal_mode=WAL` on every short-lived connection is unnecessary and can introduce lock contention. A bounded busy timeout gives transient writers time to complete; it does not replace transaction design, and prolonged lock contention must still surface as an operational error. The existing concurrent approval quota test remains the key race regression. Single-process deployment remains the supported configuration.


## Concurrent approval decision arbitration

- [x] Added a two-worker regression test racing conflicting approve/reject decisions for the same pending approval.
- [x] Assert exactly one decision succeeds, the competing decision receives a conflict, and exactly one decision audit event is written.
- [ ] Runtime execution remains pending; GitHub source verification is not a test pass.

Three cases considered: approve wins, reject wins, and the losing worker attempts a conflicting decision after the winner commits. SQLite's BEGIN IMMEDIATE serializes the read/transition/event write, so the approval cannot acquire two incompatible terminal decisions. This tests decision arbitration only; it does not authenticate the caller. The API remains intended for localhost-only use and must not be exposed to an untrusted network until operator authentication and authorization are implemented.

# Product progress

## Session 1 — runnable local dashboard baseline

### Implemented in source
- Python standard-library HTTP application and browser dashboard.
- Local SQLite persistence for tasks and structured events.
- Health endpoint, input bounds and deterministic no-network demo workflow.
- Quick-start instructions, safe environment example and status matrix.

### Not yet verified
This source delivery has not been run in a target environment. No installation, HTTP smoke test, browser test or test-suite pass is claimed.

### Risks and next steps
1. Run unit tests and HTTP smoke tests on supported Python versions.
2. Add migrations and explicit task state transitions.
3. Add Ollama provider interface with local-only network policy.
4. Implement one real research workflow with evidence provenance and citation checks.
5. Add authenticated approval decisions and a durable, idempotent executor.
6. Add isolated software workspace and test/review loop.

## Design review
- Deterministic demo is preferred over model-generated mock behavior because it is reproducible and cannot accidentally contact external services.
- SQLite is appropriate for a single local operator; it is not a shared multi-replica database.
- Browser UI uses DOM text assignment for task content rather than interpolating untrusted prompts into HTML.

## Session 2 — trace inspection API and fail-closed execution boundary

### Implemented in source
- Added `GET /api/tasks/{uuid}` returning task details, parsed result and ordered persisted events.
- Health response explicitly reports that consequential/live execution is not enabled.
- Non-demo task submission now returns HTTP 503 before creating a task. This removes the prior misleading behavior where requests could remain queued forever without a worker.
- JSON arrays/scalars are rejected with HTTP 400 rather than falling through to an internal error.
- Added subprocess-based HTTP integration tests for demo persistence and trace ordering, malformed JSON, and non-demo fail-closed behavior.
- Updated installation and test instructions.

### Verification
- GitHub source writes completed; runtime tests were not executed in this environment. The new integration tests are committed as source, not claimed as passing.
- No real model, network research, browser, or external side effect is invoked by the demo.

### Design review and failure cases
1. A task can complete but the dashboard may need an inspectable event history: task detail now returns ordered events.
2. A deployment may accidentally set demo mode off before a worker exists: task creation now fails closed instead of creating permanently queued records.
3. Malformed JSON with a valid JSON non-object value must not become a 500: the handler explicitly validates the top-level object.

### Trade-off
The standard-library synchronous demo remains deliberately simple. A durable worker, lease/claim protocol, cancellation and restart recovery should be introduced together with real model execution, rather than simulating a queue that cannot execute.


## Session 3 — idempotent task submission

### Implemented in source
- Added an additive SQLite column migration and partial unique index for non-null idempotency keys.
- Submission acquires `BEGIN IMMEDIATE` before lookup and insertion, preventing concurrent check-then-insert races.
- First submission returns HTTP 201; a replay returns the original task ID with HTTP 200.
- Keys are restricted to 8–128 safe ASCII characters.
- Added integration tests for duplicate replay and invalid keys.

### Design review
1. A client retries after losing a response: reuse the key and receive the original task.
2. Two handlers race: the SQLite write reservation and unique index allow only one record.
3. Malformed or oversized keys are rejected before database access.

### Limitations
Idempotency is opt-in and clients must persist their key. It protects task creation only; consequential external actions still require a separate execution ledger and reconciliation. Tests are committed but not run in this environment.


## Session 4 — idempotency payload binding

### Implemented in source
- A previously used idempotency key is now bound to the normalized workflow and prompt.
- Reusing the same key with a different workflow or prompt returns HTTP 409 (idempotency_key_reused) and the original task ID; it never silently returns an unrelated result.
- Added an integration test proving the conflicting request creates no second task.
- Documented the conflict contract in the README.

### Adversarial review
1. A client accidentally reuses a key for a different task: reject with 409 instead of conflating intent.
2. A retry differs only by surrounding whitespace: normalized prompts compare consistently.
3. Concurrent requests race on the same key: the existing BEGIN IMMEDIATE transaction and unique index remain the serialization boundary.

### Verification
- Updated app, integration test and README were fetched back from GitHub and their expected changes confirmed.
- Runtime tests and HTTP smoke tests were not run in this execution environment; no pass is claimed.

### Next
Introduce a real provider contract and deterministic worker lifecycle only after defining durable claims, lease expiry, cancellation and restart recovery together. Do not treat task-creation idempotency as proof that external side effects are exactly-once.


## Session 5 — concurrent idempotency regression coverage

### Implemented in source
- Added an eight-way concurrent HTTP submission test using one idempotency key and identical payload.
- The test requires exactly one HTTP 201, seven HTTP 200 replays, one shared task ID and one persisted task.
- README now documents the concurrency contract and distinguishes task-creation idempotency from exactly-once external execution.

### Failure cases considered
1. Simultaneous retries after a lost response must converge on one task.
2. A duplicate arriving while the first transaction is active must wait for the transaction boundary rather than race a check-then-insert.
3. A database uniqueness constraint remains the final invariant if application code changes.

### Verification
- Test and documentation changes were committed through the GitHub connector.
- Runtime execution remains unavailable in this run; the new concurrency test is not claimed as passing.

### Design trade-off
SQLite's immediate write transaction is sufficient for this single-process, local deployment. If multiple application hosts or a high write rate become requirements, move the invariant into a server database and use a durable worker claim/lease table. Do not add distributed locking before there is a distributed deployment.


## Session 6 — local-only Ollama provider boundary

### Implemented in source
- Added a standalone Ollama adapter for model discovery and non-streaming chat.
- Endpoint validation permits only HTTP loopback on port 11434; non-loopback hosts, HTTPS endpoints, credentials and alternate ports are rejected to prevent accidental remote transmission.
- Added request timeouts, response-size bounds, JSON/object validation, model/prompt bounds and explicit provider errors.
- Added mocked tests for endpoint restrictions, model discovery, chat request shape, malformed responses and input bounds.

### Three design cases reviewed
1. A developer configures a cloud URL by mistake: endpoint validation rejects it before network access.
2. Ollama returns malformed or oversized output: adapter fails closed rather than passing untrusted data onward.
3. Ollama is unavailable: a bounded provider error is surfaced; there is no implicit cloud escalation.

### Trade-off and next step
The adapter is deliberately separate from task execution. Wire it only after introducing durable worker claims, explicit state transitions, cancellation and restart recovery. Non-streaming chat keeps the initial contract simple; add streaming and structured-output capability detection only with provider-specific tests.

### Verification
- New provider source and mocked tests were committed to the feature branch.
- This run did not execute Python tests or a live Ollama connection. No runtime pass or deployment readiness is claimed.


## Session 7 — provider boundary regression hardening

### Implemented
- Corrected a malformed escaped newline in the provider test source that made the test module syntactically invalid.
- Expanded provider tests to cover invalid JSON, oversized responses, query-string endpoint rejection, system-prompt bounds and configured timeout propagation.
- Kept the adapter isolated from task execution: this is deliberate until durable worker semantics exist.

### Verification
- Executed the provider tests locally against the exact provider source fetched from the target branch and the revised test module: **8 tests passed**.
- No live Ollama server was available or contacted.
- The full application integration suite was not run in this session.
- The updated test file was committed to the feature branch; deployment readiness is not claimed.

### Adversarial review
1. A URL with a query string must not smuggle a redirect target into configuration: reject it before opening a connection.
2. A malformed or oversized provider response must fail closed, not become workflow instructions.
3. Timeouts must be passed through to the HTTP transport so a stalled local server cannot hold a worker indefinitely.

### Trade-off
Mock tests prove the request/response contract and validation logic, not compatibility with every Ollama release or installed model. Live compatibility and context/token metadata remain separate verification tasks.

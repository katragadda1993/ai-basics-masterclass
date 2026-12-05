# Platform progress

Updated: 2026-12-05

## Current vertical slice

- [x] FastAPI application and browser dashboard
- [x] Local OpenAI-compatible model adapter (Ollama default)
- [x] Scoped, read-only workspace tools
- [x] SQLite task/event history
- [x] Server-Sent Events progress stream
- [x] Markdown report artifacts
- [x] Explicit deterministic offline demo path (this session)
- [x] Persistent idempotency keys for duplicate-safe task submission
- [x] Durable SQLite queue, atomic claims and startup requeue (single worker; no workflow checkpoints yet)
- [ ] Cancellation and resumable workflow checkpoints
- [ ] Approval records and consequential-action gates
- [ ] External research adapter with evidence/source validation
- [ ] Isolated software engineering workflow and test/review loop
- [ ] Browser, data and document adapters
- [ ] Settings UI and provider profiles
- [ ] Dependency lockfile and reproducible image build

## Offline demo behavior

The dashboard checkbox submits a task with `demo: true`. The backend uses only the scoped workspace file tools, stores task state/events in SQLite, and writes a Markdown preview. It does not contact the configured model endpoint. The preview is intentionally not presented as AI synthesis.

## Verification status

Three focused unit tests were added for evidence excerpts, empty workspaces and draft-preview labeling. GitHub Actions run 47480212880 for commit `8f4dcb3af14be8517cead65cbf91dba02c0b7fd9` completed successfully. The subsequent documentation-only commit has not yet been verified by CI. No live model or Docker smoke test was run in this environment.

## Latest change: duplicate-safe task submission

`POST /api/tasks` accepts an optional `Idempotency-Key`. The key and SHA-256 request fingerprint are persisted in SQLite with a unique partial index. Retrying the same request returns the original task ID; reusing the key with a different payload returns HTTP 409. Existing databases are upgraded at startup using additive column migrations. This prevents duplicate task creation on client/network retries; it does not provide worker recovery.

## Next implementation milestone

Move task execution out of in-process FastAPI background tasks into a persistent, recoverable worker queue. Add explicit state transitions and restart recovery before adding more workflow adapters.


## Session 4: documentation consistency

Corrected the feature matrix so offline demo is consistently marked implemented, clarified that idempotency keys are stored with task records, and added a retry-safe API example. The previous application-code commit passed CI; this documentation update is awaiting its own workflow run. No runtime deployment claim is made.


### Additional API-level coverage

Added FastAPI TestClient tests for same-key/same-payload reuse, same-key/different-payload HTTP 409, and short-key HTTP 400. These are committed but await the CI run for commit `db8fed5c2d120118ebc087a2088636e48c63fef5`.


## Session 5: durable task queue

Added a SQLite-backed worker loop. New submissions remain queued until atomically claimed; claims increment an attempts counter. Application startup requeues tasks left in `running` after a crash. Worker execution uses the existing demo/model workflows and caps retries at three by default (`WORKER_MAX_ATTEMPTS`, max 5). Added unit tests for atomic claim behavior and restart requeue. This remains single-process: do not run multiple app replicas against one SQLite file. A killed workflow restarts from its beginning, not its last internal step. CI/runtime verification for this commit is pending.


## Session 6: cooperative cancellation

Added a persisted cancellation-request flag and additive startup migration. Queued tasks can be cancelled immediately; running model workflows check the flag between model/tool rounds and transition to `cancelled` without writing a completed report. Added a cancellation endpoint and dashboard control, plus database-level tests for queued, running and unknown tasks. Cancellation is cooperative: it cannot interrupt an in-flight model HTTP request until that request returns. Worker timeouts and durable step checkpoints remain future work. CI and live runtime verification for this session are pending.


## Session 7: cancellation and bounded execution hardening

- [x] Check cancellation before each model round and before each tool execution.
- [x] Check cancellation before writing a model-generated report; cancellation produces a terminal cancelled state rather than a completed artifact.
- [x] Add a configurable worker task timeout (default 900 seconds; minimum 10 seconds).
- [x] On startup, recover interrupted tasks according to cancellation state and retry budget; exhausted tasks become failed instead of remaining queued forever.
- [x] Record startup recovery outcomes as task events.
- [x] Add regression tests for recovery of cancellation requests and exhausted attempts.

Verification: changes and tests are committed; GitHub Actions result and live application smoke test are not yet confirmed. A timeout cancels the coroutine but cannot guarantee an underlying remote service stopped processing its request. The worker remains single-process and SQLite-backed; workflow step checkpoints are still not implemented.

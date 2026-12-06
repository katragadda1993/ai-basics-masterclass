# Platform progress

Updated: 2026-12-06

## Current vertical slice

- [x] FastAPI application and browser dashboard
- [x] Local OpenAI-compatible model adapter (Ollama default)
- [x] Scoped, read-only workspace tools
- [x] SQLite task/event history and durable queue
- [x] Server-Sent Events progress stream
- [x] Markdown report artifacts
- [x] Deterministic offline demo path
- [x] Idempotent task submission
- [x] Atomic worker claims, bounded retries and startup recovery
- [x] Cooperative cancellation endpoint and dashboard control
- [x] Worker finalizes pending cancellation after timeout or workflow exception
- [x] Atomic cancellation precedence during retry/failure finalization
- [x] Persistent workflow-step table and checkpoint primitives (start, complete-once, fail, list, reset interrupted steps)
- [x] Offline demo workflow resumes completed report checkpoints after restart
- [x] Task recovery resets only interrupted step rows; completed step outputs are preserved
- [x] Task step-inspection API (`GET /api/tasks/{id}/steps`)
- [x] Dashboard execution-step timeline for persisted checkpoint records
- [x] Exclusive checkpoint claims return explicit ownership; repeated concurrent claim is denied
- [x] Checkpoint completion and failure require the current per-claim token; stale or unrelated executions cannot finalize a step
- [x] Checkpoint position and serialized input are immutable across retries; identity mismatch is rejected
- [x] Regression tests added for competing claims, immutable identity and failed-step reclaim
- [ ] Model-backed workflow checkpoint integration
- [ ] Approval records and consequential-action gates
- [ ] External research adapter with evidence/source validation
- [ ] Isolated software engineering workflow and test/review loop
- [ ] Browser, data and document adapters
- [ ] Settings UI and provider profiles
- [ ] Dependency lockfile and reproducible image build

## Offline demo behavior

The dashboard checkbox submits a task with `demo: true`. The backend uses scoped workspace file tools, stores task state/events in SQLite, and writes a Markdown preview. It does not contact the model endpoint. The preview is deterministic evidence extraction, not AI synthesis.

## Current operational boundaries

The queue is a single-process SQLite worker. Offline demo report generation and artifact writing use persisted checkpoints; completed outputs are retained across startup recovery and exposed through `GET /api/tasks/{id}/steps`. Other workflows still restart from the beginning because model/tool rounds are not checkpointed. The dashboard now renders recorded step status, timestamps, errors, and stored outputs. Step claims use an immediate SQLite transaction and return `claimed=true` only to the execution that changed a pending/failed step to running. Each successful claim receives a fresh opaque token; completion and failure updates require that token, so a stale execution cannot finalize a step after it has been reclaimed. Step-inspection responses explicitly strip claim tokens because they are execution capabilities, not display data. A duplicate caller receives `claimed=false`; the offline runner refuses to execute that step. Reusing a step key with changed position or serialized input raises an identity error instead of silently accepting stale checkpoint data. Retries are bounded (default three, maximum five). Cancellation is cooperative and cannot interrupt an in-flight provider HTTP request. Retry/failure finalization rechecks cancellation inside an immediate transaction, preventing a cancelled task from being requeued. Terminal tasks are not reopened by late finalizers.

## Verification

Focused tests are in `tests/`. A commit or test file being present on GitHub is not proof of execution. Record CI run URLs and local smoke-test results here only after observing them. No live model/Docker deployment is claimed by this progress update.

## Checkpoint implementation boundary

The database has a `workflow_steps` table with ordered, uniquely keyed steps and persisted input/output JSON, status, errors, and timestamps. Claims are serialized with `BEGIN IMMEDIATE`, expose ownership to the caller, and reject changes to a step's immutable position/input identity. The offline demo runner now checkpoints report generation and artifact writing, reuses a completed report after restart, and writes the artifact idempotently to its task-specific path. Startup recovery resets only `running` step rows to `pending` while preserving completed outputs. `GET /api/tasks/{id}/steps` exposes ordered step records. Model-backed workflows do not yet use checkpoints, The dashboard renders persisted step records. This is a single-process SQLite deployment; no distributed lease or multi-replica coordination is claimed.

## Next milestone

Extend the checkpoint contract to model-backed tool rounds and add a CI-backed crash-recovery test run. Then build the first external-source research workflow with explicit source URLs, fetch boundaries, evidence validation and citation output.

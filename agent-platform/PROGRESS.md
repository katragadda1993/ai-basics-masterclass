# Platform progress

Updated: 2026-12-05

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
- [x] Persistent workflow-step table and checkpoint primitives (start, complete-once, fail, list, reset interrupted steps); workflow integration and end-to-end resume still pending
- [ ] Approval records and consequential-action gates
- [ ] External research adapter with evidence/source validation
- [ ] Isolated software engineering workflow and test/review loop
- [ ] Browser, data and document adapters
- [ ] Settings UI and provider profiles
- [ ] Dependency lockfile and reproducible image build

## Offline demo behavior

The dashboard checkbox submits a task with `demo: true`. The backend uses scoped workspace file tools, stores task state/events in SQLite, and writes a Markdown preview. It does not contact the model endpoint. The preview is deterministic evidence extraction, not AI synthesis.

## Current operational boundaries

The queue is a single-process SQLite worker. Startup recovery requeues interrupted work from the beginning; there are no durable per-step checkpoints. Retries are bounded (default three, maximum five). Cancellation is cooperative and cannot interrupt an in-flight provider HTTP request. The worker checks cancellation before retrying after timeout or workflow exception, and the database now rechecks it inside an immediate transaction while finalizing retry/failure. This closes the check-then-act race where cancellation could arrive between the worker check and retry write. Terminal tasks are not reopened by late finalizers.

## Verification

Focused tests are in `tests/`. A commit or test file being present on GitHub is not proof of execution. Record CI run URLs and local smoke-test results here only after observing them. No live model/Docker deployment is claimed by this progress update.

## Checkpoint implementation boundary

The database now has a `workflow_steps` table with ordered, uniquely keyed steps and persisted input/output JSON, status, errors, and timestamps. `start_step`, `complete_step`, `fail_step`, `list_steps`, and `reset_interrupted_steps` provide primitives; completion is a conditional one-time transition and emits an event. Existing workflow runners do not yet call these APIs, startup recovery does not yet reset step rows automatically, and task execution does not yet resume from completed outputs. Treat checkpoint integration and crash-recovery tests as pending.

## Next milestone

Integrate checkpoint primitives into the workflow runner and task recovery path, expose step traces through the API/dashboard, and add tests for idempotent completion and restart from the last completed step. After that, build the first external-source research workflow with explicit source URLs, fetch boundaries, evidence validation and citation output.

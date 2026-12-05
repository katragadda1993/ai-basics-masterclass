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
- [ ] Workflow-level checkpoints and step resume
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

## Next milestone

Persist named workflow steps and outputs, add atomic checkpoint transitions, then test restart recovery from the last completed step. After that, build the first external-source research workflow with explicit source URLs, fetch boundaries, evidence validation and citation output.

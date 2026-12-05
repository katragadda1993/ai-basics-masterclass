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
- [ ] Durable queue, checkpoints, cancellation and restart recovery
- [ ] Approval records and consequential-action gates
- [ ] External research adapter with evidence/source validation
- [ ] Isolated software engineering workflow and test/review loop
- [ ] Browser, data and document adapters
- [ ] Settings UI and provider profiles
- [ ] Dependency lockfile and reproducible image build

## Offline demo behavior

The dashboard checkbox submits a task with `demo: true`. The backend uses only the scoped workspace file tools, stores task state/events in SQLite, and writes a Markdown preview. It does not contact the configured model endpoint. The preview is intentionally not presented as AI synthesis.

## Verification status

Three focused unit tests were added for evidence excerpts, empty workspaces and draft-preview labeling. GitHub Actions status for the latest branch commits was not available during this update; do not treat the code as CI-passed or deployed until the workflow completes. No live model or Docker smoke test was run in this environment.

## Latest change: duplicate-safe task submission

`POST /api/tasks` accepts an optional `Idempotency-Key`. The key and SHA-256 request fingerprint are persisted in SQLite with a unique partial index. Retrying the same request returns the original task ID; reusing the key with a different payload returns HTTP 409. Existing databases are upgraded at startup using additive column migrations. This prevents duplicate task creation on client/network retries; it does not provide worker recovery.

## Next implementation milestone

Move task execution out of in-process FastAPI background tasks into a persistent, recoverable worker queue. Add explicit state transitions and restart recovery before adding more workflow adapters.

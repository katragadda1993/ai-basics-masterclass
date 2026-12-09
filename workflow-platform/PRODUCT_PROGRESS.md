# Product progress

## Session 12 — local model adapter

- Added `provider.py` with a local-only Ollama adapter, model discovery and bounded non-streaming generation.
- Added explicit API endpoints for model listing and generation; demo workflows remain deterministic and do not contact the provider.
- Added five provider unit tests for loopback policy, endpoint path/query rejection and input bounds.
- Documented setup and the provider API. No cloud fallback exists.

## Session 11 — initial runnable product slice

- Added FastAPI service, SQLite task/event persistence, task submission/history API and browser UI.
- Added deterministic demo research and planning handlers. Demo research explicitly states that it queried no sources.
- Added optional idempotency key handling and startup recovery of interrupted running rows.
- No external side effects are available.

## Verification status

Source files were reviewed during authoring. Runtime installation, automated tests, HTTP smoke tests and live inference have **not** been run in this environment. Do not label this deployment-ready until those checks pass.

## Next sequence

1. Add tests for API, idempotency, persistence, restart recovery and prompt bounds.
2. Add Ollama provider abstraction with strict local-only URL policy and mock tests.
3. Add durable worker claims, leases, checkpoints, cancellation and retry limits.
4. Implement source retrieval/evidence validation before calling research end-to-end.
5. Add approvals/audit UI before any consequential integration.
6. Add isolated software workspace workflow and test/review loop.
7. Add browser, data, document, planning and orchestration workflows incrementally.

## Design review

- Deterministic handlers are preferred over multi-agent delegation until evaluation shows a measurable quality gain.
- Restart requeue is a minimal recovery behavior, not a full lease protocol; duplicate execution protection remains a required follow-up.
- Untrusted source content must remain data, never policy or tool instructions.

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

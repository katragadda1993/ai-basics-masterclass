# Product implementation progress

Branch: `agent-platform/local-first-mvp`

## Current release

- [x] Local-first FastAPI application and browser UI
- [x] Ollama/OpenAI-compatible model adapter
- [x] Workspace-scoped list/read/search tools
- [x] Workspace research and document drafting workflows
- [x] SQLite task/event history and Markdown artifacts
- [x] Docker Compose and native Python launch paths
- [x] Live task progress via Server-Sent Events
- [x] Explicit implemented/planned capability matrix and troubleshooting guide

## Next implementation sequence

1. Durable job runner, state transitions, retries, timeouts, cancellation and restart recovery.
2. Demo/mock provider and deterministic end-to-end smoke test.
3. Evidence-backed external research adapter with URL allowlist, fetch limits and citation validation.
4. Sandboxed software workflow with tests and review; no host execution privileges.
5. Approval records and gated side-effect adapter contract.
6. Provider profiles, settings UI and local model capability/context detection.
7. Browser and data workflows; evaluate before introducing multi-agent orchestration.

## Verification discipline

Do not label a feature complete until tests exercise its success and failure paths. CI unit tests are not equivalent to a live Ollama workflow or a user-machine deployment.

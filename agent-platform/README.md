# Local Agent Platform — starter vertical slice

This directory is a small, runnable local-first demo application, not a claim that the full product suite is complete. Live execution deliberately fails closed until a real worker/provider is configured. It uses Python's standard library, SQLite and a browser UI to establish an installable task/history baseline.

## Quick start

Requires Python 3.10+.

```bash
cd agent-platform
python app.py
```

Run the HTTP integration tests in another terminal:

```bash
python -m unittest discover -s tests -v
```

Open http://127.0.0.1:8787. Submit a task and inspect its persisted result in Task history.

Configuration can be supplied as environment variables:

```bash
DEMO_MODE=true HOST=127.0.0.1 PORT=8787 python app.py
```

Health check: `curl http://127.0.0.1:8787/api/health`

Task example:

```bash
curl -s http://127.0.0.1:8787/api/tasks \
  -H 'Content-Type: application/json' \
  -d '{"workflow":"research","prompt":"Compare three project planning approaches and summarize trade-offs."}'
```

## What is implemented

- Browser dashboard for task submission and persisted task history.
- SQLite task and event tables, WAL mode and bounded busy timeout.
- Input size, workflow and prompt validation.
- Deterministic demo adapter; no model or network calls in demo mode.
- Health endpoint and standard-library-only runtime.
- Per-task detail endpoint with ordered execution-event trace.
- Explicit 503 response when live execution is requested but no worker is configured (prevents silently stuck tasks).
- HTTP integration tests for demo persistence, trace ordering, malformed JSON, fail-closed live mode and concurrent duplicate submissions.

## Not implemented yet

Live model inference, real research retrieval/citation verification, isolated code execution, browser automation, data processing adapters, authentication, settings UI, approval execution, cancellation, worker recovery, Docker deployment and multi-workflow orchestration. Non-demo task submission now returns HTTP 503 and creates no task until a real worker is configured.

## Safety boundary

Bind to loopback for local use. Do not expose this development server to an untrusted network: it has no authentication or CSRF protection. Demo mode makes no external calls and performs no consequential actions. API keys are not accepted or stored by this starter.

## Architecture choice

A standard-library HTTP server plus SQLite minimizes setup friction and dependency surface for the first vertical slice. It is appropriate for a single-user local prototype. Before concurrent multi-user or distributed deployment, add authentication, a migration framework, a durable worker/lease model, and a production ASGI server/database.

## Troubleshooting

- Port occupied: set `PORT=8788`.
- Permission error: set `AGENT_DATA_DIR` to a writable directory.
- Health reports unavailable: inspect server output and ensure the data directory is writable.
- Do not use `HOST=0.0.0.0` on an untrusted network.

## Status

| Capability | Status |
|---|---|
| Dashboard, task submission, history | Implemented; runtime verification pending |\n| Per-task event trace API | Implemented; integration test added |\n| Live-mode fail-closed guard | Implemented; integration test added |
| SQLite persistence and health | Implemented; runtime verification pending |
| Demo mode | Implemented; runtime verification pending |
| Local model provider | Planned |
| Research and software workflows | Planned |
| Approval execution and auth | Planned |
| Docker and native packaging | Native starter only |


## Safe client retries

For clients that may retry after a network timeout, send a stable `Idempotency-Key` header (8–128 ASCII letters, digits, dot, underscore, colon or hyphen). Reuse the exact key for the same logical submission. The first request returns HTTP 201; a replay returns HTTP 200 and the original task ID. Reusing a key with a different workflow or prompt returns HTTP 409 (`idempotency_key_reused`). This protects task creation only; it does not authorize or deduplicate consequential external actions.

```bash
curl -s http://127.0.0.1:8787/api/tasks \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: research-compare-0001' \
  -d '{"workflow":"research","prompt":"Compare three planning approaches."}'
```


## Concurrency behavior

The idempotency integration suite includes an eight-request concurrent replay case. All requests use one stable key and identical normalized payload; the expected result is one HTTP 201, seven HTTP 200 replays, one shared task ID and exactly one database task. This is a regression test for SQLite write-transaction serialization, not a claim of exactly-once external execution.


## Local model adapter foundation (Session 6)

A standalone, typed-by-contract Ollama adapter is available in `provider.py`. It supports model discovery (`/api/tags`) and non-streaming chat (`/api/chat`). It deliberately restricts endpoints to HTTP loopback on the standard Ollama port, has bounded timeouts and response sizes, validates response shapes, and never silently falls back to a cloud provider.

Mocked provider contract tests are in `tests/test_provider.py`; they require no Ollama installation. Run them together with the HTTP tests using:

```bash
python -m unittest discover -s tests -v
```

This adapter is not yet wired into task execution or the settings UI. It is an isolated provider boundary, not a claim that live workflows are enabled. Streaming, structured-output validation, model context metadata and capability negotiation remain future work.


## Provider adapter regression verification

The Ollama provider tests include endpoint policy, model discovery, request shape, timeout propagation, invalid JSON, malformed response, oversized response and input-bound checks. In the latest development verification, the provider module and revised test file were fetched from the feature branch and executed locally:

```bash
python -m unittest discover -s tests -p 'test_provider.py' -v
```

Result: **8 tests passed**. This does not verify a live Ollama installation or the full application integration suite. The provider is still not connected to the task worker.

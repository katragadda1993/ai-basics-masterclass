# Local Agent Platform — starter vertical slice

This directory is a small, runnable local-first application, not a claim that the full product suite is complete. It uses Python's standard library, SQLite and a browser UI to establish an installable task/history baseline.

## Quick start

Requires Python 3.10+.

```bash
cd agent-platform
python app.py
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

## Not implemented yet

Live model inference, real research retrieval/citation verification, isolated code execution, browser automation, data processing adapters, authentication, settings UI, approval execution, cancellation, worker recovery, Docker deployment and multi-workflow orchestration. The non-demo mode currently records queued tasks only; it is not a worker.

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
| Dashboard, task submission, history | Implemented; runtime verification pending |
| SQLite persistence and health | Implemented; runtime verification pending |
| Demo mode | Implemented; runtime verification pending |
| Local model provider | Planned |
| Research and software workflows | Planned |
| Approval execution and auth | Planned |
| Docker and native packaging | Native starter only |

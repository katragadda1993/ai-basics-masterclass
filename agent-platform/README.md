# Agent Platform

A standalone, local-first agentic software product, separate from the AI learning curriculum.

> **Status: early runnable vertical slice, not production-ready.** The current release provides a browser UI, persistent task history and real Ollama chat. It does not yet provide autonomous tool use, repository edits, connected MCP transports or multi-agent orchestration.

## What works now

- Web UI at `/` for selecting an installed local model, submitting a prompt and viewing task history.
- Ollama model discovery via `GET /v1/models`.
- Local chat execution via `POST /v1/tasks`.
- SQLite persistence for successful and failed tasks.
- Task history via `GET /v1/tasks` and `GET /v1/tasks/{task_id}`.
- Loopback-only Ollama URL validation, redirects disabled, environment proxy use disabled, bounded HTTP timeouts.
- Local-only privacy mode by default; no cloud provider or fallback.
- Transport-independent MCP policy, catalog validation/cache and invocation boundary. These are primitives, not a connected MCP client.

## Quick start

Python 3.11+:

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
```

Install and start [Ollama](https://ollama.com/), then pull a model. For example:

```bash
ollama pull qwen2.5:7b
```

Start the app:

```bash
uvicorn agent_platform.api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. API documentation is at `/docs` in development mode.

The model name is selected from models actually returned by the local Ollama server. The example model may be too large for some computers; choose a smaller model if needed.

## API

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/v1/models
curl -X POST http://127.0.0.1:8000/v1/tasks \
  -H 'content-type: application/json' \
  -d '{"model":"qwen2.5:7b","prompt":"Explain the key design tradeoffs of a durable job queue."}'
curl http://127.0.0.1:8000/v1/tasks
```

## Configuration

Copy `.env.example` to `.env`. The Ollama endpoint must be localhost or a loopback IP; remote hosts are rejected in this initial privacy-preserving release. The database is local SQLite. Do not commit credentials or private prompts.

## Local quality gates

```bash
python -m pytest
ruff check .
ruff format --check .
mypy src
```

No hosted CI checks are configured or enabled. Tests must be run locally after installation; repository writes are not evidence that tests passed.

## Capability status

| Capability | Status |
|---|---|
| Standalone project folder | Implemented |
| Browser UI, prompt submission and task history | Implemented |
| Ollama model discovery and chat | Implemented; requires local Ollama |
| SQLite task persistence and failure recording | Implemented |
| Loopback-only model network boundary | Implemented; needs independent security review |
| MCP local grants, schema validation and invocation gate | Implemented as transport-independent primitives; runtime verification required |
| MCP one-time approval consumption | Implemented in-process; not durable across restart/processes |
| MCP stdio/Streamable HTTP transports and lifecycle | Planned |
| Durable approval UI and audit integration | Planned |
| Repository-aware coding workflow | Planned |
| VS Code extension and CLI | Planned |
| Docker sandbox/native execution profiles | Planned |
| Research/data/browser/business workflows | Planned |
| Local evaluation benchmark and release gates | Planned |

## Security boundary

This first slice sends the submitted prompt only to the configured loopback Ollama endpoint. It does not execute shell commands, inspect arbitrary files, call MCP servers or perform external side effects. Keep the service bound to localhost. Do not expose it to a network without authentication, authorization, CSRF review and a hardened deployment boundary.

MCP approval digests are consumed once per running host instance before dispatch. If a remote call fails ambiguously, obtain a new approval after inspecting remote state; automatic retry is intentionally absent. A durable, transactional approval ledger is required before multi-worker deployment.

See [docs/SECURITY.md](docs/SECURITY.md), [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md), [docs/MCP_POLICY.md](docs/MCP_POLICY.md) and [STATUS.md](STATUS.md).

## Roadmap

1. Durable task worker, cancellation, idempotency and task event stream.
2. Model gateway abstraction and structured tool-call support.
3. MCP SDK-backed client with mock server, local grants and persistent one-time approvals.
4. Repository-scoped read tools, then sandboxed write/test workflows.
5. VS Code extension, CLI, Docker execution and benchmark suite.
6. Additional providers and workflows after compatibility and security testing.

The software license follows the repository's MIT license. Third-party dependencies retain their own licenses.

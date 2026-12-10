# Agent Platform

A standalone, local-first agentic software product, separate from the AI learning curriculum.

> **Status: early runnable vertical slice, not production-ready.** The current release provides a browser UI, persistent task history and real Ollama chat. It does not yet provide autonomous tool use, repository edits, MCP execution or multi-agent orchestration.

## What works now

- Web UI at `/` for selecting an installed local model, submitting a prompt and viewing task history.
- Ollama model discovery via `GET /v1/models`.
- Local chat execution via `POST /v1/tasks`.
- SQLite persistence for successful and failed tasks.
- Task history via `GET /v1/tasks` and `GET /v1/tasks/{task_id}`.
- Loopback-only Ollama URL validation, redirects disabled, environment proxy use disabled, bounded HTTP timeouts.
- Local-only privacy mode by default; no cloud provider or fallback.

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

No hosted CI checks are configured or enabled. Tests have been added; run them locally after installation. A successful GitHub write is not evidence that tests passed.

## Capability status

| Capability | Status |
|---|---|
| Standalone project folder | Implemented |
| Browser UI, prompt submission and task history | Implemented |
| Ollama model discovery and chat | Implemented; requires local Ollama |
| SQLite task persistence and failure recording | Implemented |
| Loopback-only model network boundary | Implemented; needs independent security review |
| Agent planning and controlled tool execution | Planned |
| Repository indexing, diffs and coding workflow | Planned |
| MCP host, server manager, GitHub MCP | Planned |
| Approval/policy engine and audit log | Planned |
| VS Code extension and CLI | Planned |
| Docker sandbox and native execution | Planned |
| vLLM and llama.cpp adapters | Planned |
| Evaluation benchmark and release gates | Planned |

## Security boundary

This first slice sends the submitted prompt only to the configured loopback Ollama endpoint. It does not execute shell commands, inspect arbitrary files, call MCP servers or perform external side effects. Keep the service bound to localhost. Do not expose it to a network without authentication, authorization, CSRF review and a hardened deployment boundary.

See [docs/SECURITY.md](docs/SECURITY.md) and [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md).

## Roadmap

1. Durable background task worker, cancellation, idempotency and task event stream.
2. Model gateway abstraction and structured tool-call support.
3. MCP client/host with mock server, least-privilege policy and approval workflow.
4. Repository-scoped read tools, then sandboxed write/test workflows.
5. VS Code extension, CLI, Docker execution and benchmark suite.
6. Additional model providers and workflows after compatibility and security testing.

The software license follows the repository's MIT license. Third-party dependencies retain their own licenses.


## Latest engineering increment — MCP policy foundation

A transport-independent policy module now provides fail-closed local grants. Read access requires an exact server/tool grant; writes and consequential actions are approval-gated per invocation; approval digests bind to the exact argument payload; tool text is type-checked and size-bounded. This is a security primitive, **not yet a connected MCP host**. See [MCP policy design](docs/MCP_POLICY.md) and [status matrix](STATUS.md).


### MCP invocation boundary increment

`MCPHost` now joins the cached JSON Schema validator with the local grant policy and an injected transport interface. It validates arguments before any transport call, denies missing/disabled grants, returns a pending approval decision for writes, binds approval to the exact server/tool/argument digest, bounds serialized result size, rejects non-JSON results and bounds returned text. It intentionally does not retry calls: after a timeout a remote write may already have committed. Approval persistence, one-time consumption, transport lifecycle and audit storage are still required before production use. Tests are added but have not been executed in this environment.

### MCP catalog cache increment

A transport-independent catalog cache now validates unique tool names and object input schemas, rejects non-JSON metadata, computes a deterministic SHA-256 fingerprint, replaces snapshots when advertised metadata changes, supports explicit invalidation, and returns only explicitly selected tool schemas for a task. Server descriptions remain untrusted metadata; the cache does not grant permission or invoke tools. Draft 2020-12 JSON Schema validation now rejects malformed schemas and invalid invocation arguments; cached metadata is defensively copied to prevent caller mutation. MCP transports, server lifecycle, persistent cache and audit integration remain unimplemented. See `src/agent_platform/mcp/catalog.py` and `tests/test_mcp_catalog.py`.

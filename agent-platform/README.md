# Agent Platform

A standalone, local-first agentic software product, separate from the AI learning curriculum.

> **Status: early runnable vertical slice, not production-ready.** The current release provides a browser UI, persistent task history and real Ollama chat. It does not yet provide autonomous tool use, repository edits, connected MCP transports or multi-agent orchestration.

## What works now

- Web UI at `/` for selecting an installed local model, submitting a prompt and viewing task history.
- Ollama model discovery via `GET /v1/models`; local chat via `POST /v1/tasks`.
- SQLite persistence for successful and failed tasks; history via `GET /v1/tasks` and `GET /v1/tasks/{task_id}`.
- Loopback-only Ollama URL validation, redirects disabled, environment proxy use disabled and bounded HTTP timeouts.
- Local-only privacy mode by default; no cloud provider or fallback.
- Transport-independent MCP policy, schema validation/cache and invocation gate. These are primitives, not a connected MCP client.
- Opaque, argument-bound, single-use approval tickets in one host process; ticket consumption is atomic before dispatch.

## Quick start

Python 3.11+:

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
```

Install and start [Ollama](https://ollama.com/), then pull a model:

```bash
ollama pull qwen2.5:7b
uvicorn agent_platform.api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. Choose a model actually listed by the local Ollama server. Select a smaller model if resources are constrained.

## API example

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/v1/models
curl -X POST http://127.0.0.1:8000/v1/tasks \
  -H 'content-type: application/json' \
  -d '{"model":"qwen2.5:7b","prompt":"Explain durable job queue tradeoffs."}'
curl http://127.0.0.1:8000/v1/tasks
```

## Quality gates

```bash
python -m pytest
ruff check .
ruff format --check .
mypy src
```

No hosted CI checks are configured or enabled. A GitHub write is not evidence that tests passed.

## Capability status

| Capability | Status |
|---|---|
| Standalone folder, web UI, Ollama chat and SQLite history | Implemented |
| Loopback-only model boundary | Implemented; independent review pending |
| MCP local grants, schema validation, deterministic catalog and invocation gate | Implemented as transport-independent primitives |
| MCP opaque one-time approval tickets | Implemented in-process; not durable across restart/processes |
| MCP stdio/Streamable HTTP, lifecycle and remote OAuth | Planned |
| Persistent approvals, audit UI, progress/cancel/reconnect/pagination | Planned |
| Repository-aware coding workflow and sandbox | Planned |
| VS Code extension and CLI | Planned |
| Docker sandbox/native execution profiles | Planned |
| Research/data/browser/business workflows | Planned |
| Evaluation benchmark and release gates | Planned |

## Security boundary

The current app sends submitted prompts only to configured loopback Ollama. It does not execute shell commands, inspect arbitrary files, call MCP servers or perform external side effects. Keep it bound to localhost; do not expose it without authentication, authorization, CSRF review and hardened deployment controls.

An MCP approval ticket is random, bound to the exact server/tool/arguments, expires after five minutes by default (configurable within a bounded range), and is consumed once before dispatch. The default in-memory mode coordinates only one process. An optional `SQLiteApprovalStore` stores only SHA-256 ticket hashes and uses `BEGIN IMMEDIATE` transactions for cross-process single-use consumption; inject it into `MCPHost` with a shared local database path to retain pending approvals across restart. The host now accepts an `approval_store` dependency and delegates issuance/atomic consumption to it. Regression tests cover restart survival, cross-host concurrent consumption, exact-argument binding, hash-only storage, file permissions and pre-dispatch schema validation; they still require execution in a Python environment. If a remote call fails ambiguously, inspect remote state and request fresh approval; automatic retry is intentionally absent.

See [docs/SECURITY.md](docs/SECURITY.md), [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md), [docs/MCP_POLICY.md](docs/MCP_POLICY.md) and [STATUS.md](STATUS.md).

## Architecture trade-off

Three approval designs were considered: reusable argument digests (simple but replayable), process-local opaque tickets (chosen as a bounded vertical-slice improvement), and durable transactional tickets (required before multi-worker production). The chosen design prevents concurrent duplicate dispatch within one process but deliberately does not claim crash-safe approval semantics.

## Next milestones

1. Durable task worker, cancellation, idempotency and task event stream.
2. SDK-backed MCP client and mock server with persistent one-time approvals.
3. Repository-scoped read tools, then sandboxed write/test workflow.
4. VS Code extension, CLI, Docker execution and benchmark suite.
5. Additional providers/workflows after compatibility and security testing.

License follows repository MIT; dependencies retain their own licenses.

## Durable MCP approval store (new, verification pending)

```python
from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost

catalog = CatalogCache()
# Populate catalog from the connected server's validated tools first.
host = MCPHost(catalog, approval_store=SQLiteApprovalStore("./data/approvals.sqlite3"))
```

The ledger persists only ticket hashes, exact request digests and expiry timestamps. It atomically consumes a ticket before tool dispatch. Keep the SQLite file on a private local filesystem with restrictive permissions and back it up with the task database. Do not share it over an untrusted network filesystem. A remote timeout remains ambiguous and must not trigger automatic replay.


## Approval-ledger wiring (2026-12-10)

`MCPHost` accepts an optional `ApprovalStore`. Use `SQLiteApprovalStore` for durable, cross-process single-use tickets; omitting it intentionally retains the process-local development ledger. The ledger stores only ticket hashes and request digests. The host consumes approval before dispatch and never retries a potentially committed remote write automatically. The tests are committed but have not been executed in this environment.

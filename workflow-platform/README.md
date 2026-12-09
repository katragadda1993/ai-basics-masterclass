# Local Workflow Platform (initial runnable slice)

A small, local-first FastAPI + SQLite application. This is a real installable starting application, not a claim that every requested workflow is already implemented.

## Quick start

Python 3.11+:

```bash
cd workflow-platform
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Health: http://127.0.0.1:8000/health. Demo mode makes no network calls. SQLite data is stored under ./data.

## API example

```bash
curl -X POST http://127.0.0.1:8000/tasks -H 'content-type: application/json' \
  -d '{"workflow":"planning","prompt":"Prepare a one-week project launch plan"}'
curl http://127.0.0.1:8000/tasks
```

## Current capability status

| Capability | Status |
|---|---|
| Web task submission and history | Implemented |
| SQLite persistence and event trail | Implemented |
| Idempotent task submission | Implemented when key supplied |
| Deterministic research/planning demo | Implemented; not real research |
| Ollama model discovery, text generation and capability status | Implemented; local endpoint only; tool execution disabled |
| Durable worker leases/checkpoints | Planned; startup requeues interrupted runs |
| Approval UI and consequential integrations | Planned; no such actions are executed |
| Browser, repository, document and data adapters | Planned |
| Cloud providers and hybrid routing | Planned |

## Optional local model

Install and start Ollama separately, then pull a model (example: `ollama pull llama3.2:3b`). Keep `APP_MODE=demo` for deterministic workflows. The explicit provider endpoints are available at `GET /providers/ollama/models`, `GET /providers/ollama/status` and `POST /providers/ollama/generate` with JSON `{\"model\":\"llama3.2:3b\",\"prompt\":\"Draft a project plan\"}`. The adapter accepts only loopback HTTP on port 11434, does not follow redirects, bounds prompt/response sizes and has a finite timeout. It does not silently fall back to a cloud provider. The status endpoint reports observed server version/model availability and conservatively marks native tool execution as disabled and structured output as not negotiated. These provider endpoints are integration primitives; task workflows do not yet invoke them automatically.

## Safety and limitations

Demo mode does not contact external services. Do not treat its research output as sourced evidence. No email, publication, deletion, purchase, merge or other consequential action is implemented. Keep the service bound to localhost. The workspace setting is reserved for scoped adapters; arbitrary filesystem access is not exposed.

## Troubleshooting

- Port occupied: use `--port 8001`.
- Database permission error: ensure the process can create ./data.
- Provider unavailable: demo mode does not require a model server.
- For network exposure, add authentication and a reviewed deployment boundary first.

## Architecture

FastAPI provides the HTTP/UI boundary; SQLite provides a dependency-light persistent store; deterministic workflow handlers keep behavior inspectable. A separate queue system is deferred until measured concurrency requires it.

## Tests

Run the focused persistence/API tests after installation:

```bash
python -m unittest discover -s tests -v
```

These tests cover health, idempotent submission, demo-mode disclosure, unsupported workflow rejection and event history. They have been added but were not executed during this repository-only session.

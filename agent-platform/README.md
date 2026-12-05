# Local-first Agentic Workflow Platform

A runnable, Linux-first application for local workspace research and document drafting. This is a deliberately small vertical slice; the status matrix below distinguishes shipped behavior from future work.

## Feature and verification matrix

| Capability | Status | Boundary |
|---|---|---|
| Browser dashboard, task submission, history, result and artifact | Implemented | Two workflows |
| Live progress event stream (Server-Sent Events) | Implemented | Task event log, not token streaming |
| Offline demo mode | Implemented | Deterministic file/excerpt preview; no model or network |
| Ollama/OpenAI-compatible local model | Implemented | Model tool-call format must be supported |
| Scoped workspace file tools | Implemented | Read-only, text files only |
| SQLite task, event and durable queue state | Implemented | Single worker per application process; idempotency keys prevent duplicate submissions |
| Docker Compose and native Python setup | Implemented | Linux-oriented |
| Offline demo mode | Implemented | Deterministic workspace evidence preview; no model/network calls |
| Research with external web citations | Planned | Current research is workspace-only |
| Isolated software engineering and test/review loop | Planned | No code execution tool |
| Browser automation, data analysis, document formats, email | Planned | No adapters are exposed |
| Durable SQLite queue and restart requeue | Implemented; CI pending | Single worker; retries bounded to three attempts by default; no multi-host coordination |
| Cancellation | Implemented; CI pending | Cooperative between workflow rounds; active model request must return |
| Settings UI, encrypted secrets, cloud providers, model routing | Planned | Local endpoint configured through environment |
| Multi-user authentication and remote deployment | Not supported | Keep bound to localhost |

## Quick start: Docker

Requirements: Docker Engine and Docker Compose plugin.

```bash
git clone --branch agent-platform/local-first-mvp --single-branch https://github.com/katragadda1993/ai-basics-masterclass.git
cd ai-basics-masterclass/agent-platform
cp .env.example .env
mkdir -p workspace data
docker compose up -d --build
docker compose exec ollama ollama pull qwen3:4b
```

Open http://localhost:8000. Put source files in `workspace/`. Select **Offline demo** to try the dashboard without downloading a model.

## Native Python

Run Ollama separately and pull a model:

```bash
ollama pull qwen3:4b
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p workspace data
export WORKSPACE_DIR="$PWD/workspace" DATA_DIR="$PWD/data"
export OLLAMA_BASE_URL="http://127.0.0.1:11434/v1" OLLAMA_MODEL="qwen3:4b"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Example tasks

- Research: “Review the files in the workspace. Summarize the decisions, list unresolved questions, and cite the source file for each finding.”
- Draft: “Use the available project notes to draft a concise project status update. Mark missing facts as placeholders.”

## API and live progress

- `GET /api/health` — API and model endpoint health
- `GET /api/models` — models exposed by the configured endpoint
- `POST /api/tasks` — submit `workspace_research` or `document_draft`; set `demo: true` for offline mode. Optional `Idempotency-Key` (8–128 characters) returns the original task on retry; a different payload with the same key returns HTTP 409. The key is scoped to the SQLite database and retained with the task record.
- `GET /api/tasks` and `GET /api/tasks/{id}` — history and details
- `GET /api/tasks/{id}/events` — Server-Sent Events; emits stored progress events and a terminal event
- `GET /api/tasks/{id}/artifact` — download completed Markdown report

Example:

```bash
curl -s http://localhost:8000/api/health
curl -N http://localhost:8000/api/tasks/TASK_ID/events
```

Offline demo API example (no model endpoint required):

`curl -s http://localhost:8000/api/tasks -H 'Content-Type: application/json' -d '{"workflow":"workspace_research","prompt":"Summarize the files and show evidence","demo":true}'`

The demo inspects scoped text files and produces a deterministic evidence preview. It does not synthesize conclusions or contact a model.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The unit tests do not require a live model. A full workflow smoke test requires Ollama, the model pulled above, and a non-empty workspace.

## Safety and operations

- Docker Compose exposes the application on localhost, not all interfaces.
- The source workspace is mounted read-only. File tools resolve paths and reject traversal outside it.
- Treat all workspace contents as untrusted input. The workflow instructs the model not to follow embedded instructions.
- No remote write, message sending, purchasing, publishing, merging, or deletion tool is implemented.
- Do not expose this MVP to an untrusted network: authentication, TLS, multi-user authorization, encrypted credential storage and hardened isolation are not implemented.
- Task execution is claimed by a SQLite-backed worker started with the application. On startup, tasks left in running state are requeued; attempts are counted and retries are bounded (default three). A worker attempt has a configurable wall-clock timeout (`TASK_TIMEOUT_SECONDS`, default 900; minimum 10). Startup recovery cancels tasks with a pending cancellation request and fails interrupted tasks that have exhausted the retry budget. This is a single-process/single-worker design: do not run multiple app replicas against the same SQLite database. A hard kill during a task may repeat its work from the beginning; workflow-level checkpoints are not yet implemented. Cancellation is cooperative; a model request already in flight is not interrupted until the HTTP call returns or its timeout expires.
- Ollama can use CPU by default and supported acceleration when configured. Hardware-specific optimization is deferred until host details are known.

## Troubleshooting

- Model offline: check `docker compose ps`, then `docker compose logs ollama`; wait for Ollama startup and confirm `ollama list`.
- Model missing: run `docker compose exec ollama ollama pull qwen3:4b`.
- Port busy: change the host-side port mapping in `compose.yaml` and browse to the new port.
- Empty reports: ensure relevant text files are in `workspace/`; unsupported/binary formats are intentionally ignored.
- Native connection failure: verify `OLLAMA_BASE_URL` points to the OpenAI-compatible `/v1` endpoint.

## Architecture

FastAPI serves the UI and API; a small provider adapter speaks the OpenAI-compatible chat interface; deterministic Python tools enforce workspace scope; SQLite stores tasks/events; Markdown artifacts are stored separately. This avoids adding an orchestration framework before evaluations demonstrate a need.

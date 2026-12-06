# Local-first Agentic Workflow Platform

A small, runnable application for workspace research and document drafting. The feature matrix separates implemented behavior from planned capabilities.

## Feature and verification matrix

| Capability | Status | Boundary |
|---|---|---|
| Browser dashboard, task submission, history, results and step timeline | Implemented | Two workflows; timeline shows persisted steps |
| Live progress event stream | Implemented | Task events, not token streaming |
| Offline demo mode | Implemented | Deterministic evidence preview; no model/network |
| Ollama/OpenAI-compatible local model | Implemented | Tool-call format required |
| Scoped workspace file tools | Implemented | Read-only text files |
| SQLite task/event queue | Implemented | Single process/worker |
| Idempotent task submission | Implemented | Same key and payload reuse task |
| Startup recovery and bounded retries | Implemented | Model-backed workflows restart from beginning |
| Cooperative cancellation | Implemented | Between workflow/model operations |
| Workflow step checkpoints | Partial | Offline demo resumes completed steps; model-backed workflow resume is not wired yet |
| Exclusive checkpoint claims, immutable inputs and claim-token fencing | Implemented | SQLite serializes claims; completion/failure require the current opaque claim token |
| Manual end-to-end offline smoke script | Implemented | Checks health, submission, terminal state, checkpoints, events and artifact download |
| External research with cited sources | Planned | Current research is workspace-only |
| Isolated software engineering and review | Planned | No code execution tool |
| Browser automation, data analysis, email | Planned | No adapters exposed |
| Approval gates and secure settings | Planned | Consequential integrations not implemented |
| Multi-user/remote deployment | Not supported | Keep bound to localhost |

## Docker quick start

Requirements: Docker Engine and Docker Compose plugin.

```bash
git clone --branch agent-platform/local-first-mvp --single-branch https://github.com/katragadda1993/ai-basics-masterclass.git
cd ai-basics-masterclass/agent-platform
cp .env.example .env
mkdir -p workspace data
docker compose up -d --build
```

Open http://localhost:8000. Add text files to `workspace/`. Select **Offline demo** to test without downloading a model. For model-backed tasks, run:

```bash
docker compose exec ollama ollama pull qwen3:4b
```

## Native Python

Run Ollama separately, then:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p workspace data
export WORKSPACE_DIR="$PWD/workspace" DATA_DIR="$PWD/data"
export OLLAMA_BASE_URL="http://127.0.0.1:11434/v1" OLLAMA_MODEL="qwen3:4b"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Example task

Place text documents in `workspace/`, open the dashboard, choose **Workspace research**, enable **Offline demo**, and submit:

> Summarize the documents, list important evidence with file paths, and identify unanswered questions.

The offline path extracts excerpts deterministically. It does not generate synthesized conclusions.

## API

- `GET /api/health` — API/model endpoint health
- `GET /api/models` — configured endpoint models
- `POST /api/tasks` — submit `workspace_research` or `document_draft`; `demo: true` selects offline mode
- `GET /api/tasks` and `GET /api/tasks/{id}` — history/details
- `GET /api/tasks/{id}/events` — Server-Sent Events
- `GET /api/tasks/{id}/steps` — ordered workflow-step records, checkpoint status and stored outputs
- `POST /api/tasks/{id}/cancel` — cancel queued work or request cooperative cancellation
- `GET /api/tasks/{id}/artifact` — download completed Markdown output

## Tests and manual smoke check

Unit tests use temporary SQLite databases and do not require a live model:

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

With the application running, execute the separate end-to-end offline path check:

```bash
python scripts/smoke_test.py
```

Optional environment variables: `PLATFORM_URL` (default `http://127.0.0.1:8000`), `SMOKE_TIMEOUT_SECONDS` (default 45), and `SMOKE_OUTPUT` (default writes a Markdown report in the current directory). The script submits a fresh offline-demo task and verifies its persisted checkpoints, completion event and downloadable report. It uses only Python's standard library and does not call a model or external service.

A successful script run verifies the demo vertical slice only. Docker startup, native installation and model-backed inference must still be checked separately on the target machine. These checks are manual; this repository intentionally has no GitHub Actions CI workflow or required CI status checks.

## Safety and operational limits

- Docker binds the app to localhost. Do not expose this MVP to untrusted networks.
- Workspace mounts are read-only in Docker; file tools are path-scoped and text-only.
- Model-generated tool calls are untrusted: dispatch enforces an exact tool allowlist, JSON-object arguments, permitted field names, bounded string lengths and integer limits. Malformed JSON, arrays and scalar arguments are rejected rather than silently converted to empty/default arguments. Unexpected adapter exceptions are contained at the tool boundary and local exception details are not returned to the model.
- Workspace enumeration skips symbolic links; file reads resolve paths and reject targets outside the configured root. Regression tests cover external symlink escape and malformed tool arguments.
- Workspace contents are untrusted input. Model instructions explicitly prohibit treating embedded file text as trusted instructions.
- No external messages, publishing, purchasing, merging, deletion or other remote write tool is implemented.
- Authentication, TLS, multi-user authorization, encrypted credential storage and hardened process isolation are not implemented.
- SQLite worker design is single-process. Do not run multiple replicas against the same database.
- Startup recovery requeues interrupted tasks from the beginning for model-backed workflows. Offline demo checkpoints preserve completed report output and resume artifact generation.
- A checkpoint claim returns an explicit ownership flag and an opaque per-claim token. A second execution cannot claim a step already marked running; completion/failure require the current token, and step identity (position and serialized input) cannot silently change on retry.
- Retries are bounded (default three, maximum five); `TASK_TIMEOUT_SECONDS` defaults to 900 seconds.
- Cancellation is cooperative. A provider request already in flight must return or time out. If cancellation is pending when an attempt times out or raises, the worker finalizes it as cancelled rather than retrying.
- Local model mode uses the configured OpenAI-compatible endpoint. No cloud escalation is implemented.

## Troubleshooting

- Check `docker compose ps` and `docker compose logs ollama` if the model is unavailable.
- Pull the default model with `docker compose exec ollama ollama pull qwen3:4b`.
- Ensure text files are under `workspace/`; binary formats are ignored.
- For native runs, confirm `OLLAMA_BASE_URL` points to the OpenAI-compatible `/v1` endpoint.
- If the smoke script cannot connect, start the app first and verify `PLATFORM_URL`. If it times out, inspect `docker compose logs app` or the native server terminal.

## Architecture

FastAPI serves the UI/API, a compact provider adapter talks to an OpenAI-compatible local endpoint, deterministic Python tools enforce workspace scope, a SQLite worker handles bounded jobs, and Markdown files store reports. SQLite `BEGIN IMMEDIATE` makes task and step claims serializable for the supported single-process deployment. The stack avoids an orchestration framework until evaluations justify one.

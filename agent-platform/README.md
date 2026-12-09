# Local-first Agentic Workflow Platform

A small, runnable application for workspace research and document drafting. The feature matrix separates implemented behavior from planned capabilities.

## Feature and verification matrix

| Capability | Status | Boundary |
|---|---|---|
| Browser dashboard, task submission, history, results and step timeline | Implemented | Two workflows; timeline shows persisted steps |
| Live progress event stream | Implemented | Task events, not token streaming |
| Offline demo mode | Implemented | Deterministic evidence preview; no model/network |
| Ollama/OpenAI-compatible local model | Implemented | Tool-call format required |
| Local-only endpoint enforcement | Implemented | Blocks non-allowlisted hosts before requests |
| Workspace-scoped file tools | Implemented | Read-only text files; tool responses are byte-bounded |
| Model tool-call batch budget | Implemented | Rejects an oversized batch before dispatch; default 4, maximum 8 |
| Aggregate task tool-call budget | Implemented | Rejects batches that exceed remaining task budget; default 16, maximum 64 |
| SQLite task/event queue | Implemented | Single process/worker |
| Tool execution ledger UI | Implemented | Shows sanitized lifecycle, timestamps, result bytes and error codes; no raw arguments or execution tokens |
| Operator reconciliation API | Implemented | Records one immutable decision for interrupted calls; never replays or changes execution state |
| Idempotent task submission | Implemented | Same key and payload reuse task |
| Startup recovery and bounded retries | Implemented | Model-backed workflows restart from beginning |
| Cooperative cancellation | Implemented | Between workflow/model operations |
| Workflow step checkpoints | Partial | Offline demo resumes completed steps; model-backed workflow resume is not wired yet |
| External research source retrieval | Implemented, opt-in | HTTPS only; exact host allowlist required; bounded response and timeout |
| External research citation-link validation | Implemented | Retains only exact URLs fetched during the task; appends source titles and SHA-256 digests; does not prove claim entailment |
| Isolated software engineering and review | Planned | No code execution tool |
| Browser automation, data analysis, email | Planned | No adapters exposed |
| Persistent action-bound approval records | Implemented | SQLite records bind exact canonical payload digest, expiry and immutable decision; recording a decision never executes the action |
| Approval dashboard controls | Implemented | Inspect exact proposed payload; approve/reject pending records; no execution adapter is connected |
| Secure settings and authenticated operators | Planned | No credential vault or multi-user authentication |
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

## Privacy profiles

The default `PRIVACY_PROFILE=local-only` fails closed: the configured model host must match `LOCAL_MODEL_HOST_ALLOWLIST` (default: `localhost,127.0.0.1,::1,ollama,host.docker.internal`). This supports native loopback and the Compose service name while blocking accidental public API endpoints before any prompt is sent. Model HTTP clients also set `trust_env=False`, so ambient `HTTP_PROXY`, `HTTPS_PROXY`, and related proxy variables cannot silently route local prompts through an external proxy. Redirect following is not enabled by the HTTP client defaults. Do not add a public hostname to this allowlist if local-only privacy is required.

A non-local profile disables this host restriction; it is an explicit operator choice, not an automatic fallback. The current application does not implement cloud-provider credential management, hybrid escalation or per-task data-egress approval. Keep the default local-only profile until those controls exist. Endpoint host allowlisting is a configuration guard, not a complete network sandbox; restrict outbound networking at the OS/container layer for stronger isolation.

## Example task

Place text documents in `workspace/`, open the dashboard, choose **Workspace research**, enable **Offline demo**, and submit:

> Summarize the documents, list important evidence with file paths, and identify unanswered questions.

The offline path extracts excerpts deterministically. It does not generate synthesized conclusions.

## API

- `GET /api/health` — API/model endpoint health
- `GET /api/models` — configured endpoint models
- `POST /api/tasks` — submit `workspace_research`, `document_draft` or `external_research`; `demo: true` selects offline mode
- `GET /api/tasks` and `GET /api/tasks/{id}` — history/details
- `GET /api/tasks/{id}/events` — Server-Sent Events
- `GET /api/tasks/{id}/steps` — ordered workflow-step records, checkpoint status and stored outputs
- `POST /api/tasks/{id}/cancel` — cancel queued work or request cooperative cancellation
- `GET /api/tasks/{id}/artifact` — download completed Markdown output

## Tests and manual smoke check

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

With the application running:

```bash
python scripts/smoke_test.py
```

The script checks the offline-demo API path, persisted checkpoints/events and artifact download. It does not test model inference or external research. These checks are manual; there are intentionally no GitHub Actions workflows or required CI status checks.

## Provider error handling

Provider transport errors return generic operator-facing messages rather than echoing exception text, which can contain endpoint query strings or internal host details. The underlying exception remains chained for local debugging; do not expose chained tracebacks through public API responses.

## Safety and operational limits

- Docker binds the app to localhost. Do not expose this MVP to untrusted networks.
- Workspace mounts are read-only in Docker; file tools are path-scoped and text-only.
- Model-generated tool calls are untrusted: dispatch enforces an exact tool allowlist, JSON-object arguments, permitted field names, bounded strings and integer limits. Tool results are serialized as valid JSON and capped by `MAX_TOOL_OUTPUT_BYTES` (default 32 KiB, maximum 256 KiB). A model response may request at most `MAX_TOOL_CALLS_PER_RESPONSE` tools (default 4, maximum 8); an oversized batch fails closed before dispatch. Oversized results are explicitly marked as truncated previews.
- Failed workflow records and progress events use a generic public error; raw exception text is not persisted to API-visible task history.
- Worker retry finalization uses a defined generic error value for both retry scheduling and terminal failure; regression coverage checks both paths.
- Worker retry finalization and offline-demo failures also redact exception text before writing task records, events, or checkpoint error fields.
- Workspace enumeration skips symbolic links; direct reads resolve paths and reject targets outside the workspace.
- Workspace contents are untrusted input. Model instructions prohibit treating embedded file text as trusted instructions.
- No external messages, publishing, purchasing, merging, deletion or other remote write tool is implemented.
- Authentication, TLS, multi-user authorization, encrypted credential storage and hardened process isolation are not implemented.
- SQLite worker design is single-process. Do not run multiple replicas against the same database.
- Startup recovery requeues tasks only when no tool call left the reserved state; dispatched or uncertain calls require operator inspection. Offline demo checkpoints preserve completed output.
- Retries are bounded; cancellation is cooperative and provider requests may run until timeout.

## Architecture

FastAPI serves the UI/API, a compact provider adapter talks to an OpenAI-compatible local endpoint, deterministic Python tools enforce workspace scope, a SQLite worker handles bounded jobs, and Markdown files store reports. No orchestration framework is added until evaluations justify it.

## Approval payload storage limits

Approval requests now enforce a 64 KiB maximum on the complete canonical UTF-8 JSON payload, in addition to per-string, nesting and list limits. The bound is checked after serialization, so many individually valid fields cannot create an oversized approval row or inspection response. Non-finite numbers (NaN and infinities) are rejected by strict JSON serialization. Existing persisted approval payloads are rechecked against the same limits during inspection and decision; malformed, oversized or digest-mismatched records fail closed.

Focused test:

```bash
python -m unittest discover -s tests -p 'test_approvals.py' -v
```

This protects three distinct paths: one individually bounded value, a large aggregate of otherwise valid values, and non-standard numeric values. The digest still detects changes only relative to its stored digest; it is not an HMAC and does not defend against an attacker who can rewrite both payload and digest in the database. Keep the data directory private and do not expose the unauthenticated service beyond localhost.

## Retry boundary after tool dispatch

Worker retries are limited to failures that occur before any tool execution leaves the reserved state. Once a tool call is started, succeeded, failed, or interrupted, the task is terminally failed for inspection rather than replayed from the beginning. This intentionally prevents duplicate operations when a tool reports an error after a remote system may already have accepted the request. It is conservative even for current read-only tools; finer retry safety belongs in adapter-specific idempotency contracts, not a blanket worker retry.


## Operator reconciliation of uncertain executions

An interrupted tool call can have an uncertain external outcome. The reconciliation API lets a local operator record whether they independently confirmed completion, confirmed non-execution, or could not determine the outcome. A decision is immutable; repeating the same decision is idempotent and a conflicting decision returns HTTP 409. Reconciliation is an audit record only: it does not change the execution lifecycle, resume the task, or replay a tool. Inspect the affected external system before recording a conclusion. This endpoint is intended for a localhost-only single-operator deployment; authentication and multi-user attribution are not implemented.

Example:

```bash
curl -X POST http://localhost:8000/api/tasks/TASK_ID/tool-executions/EXECUTION_ID/reconciliation \
  -H 'Content-Type: application/json' \
  -d '{"decision":"unresolved","note":"External outcome could not be verified"}'
```

The API returns `replay_performed: false`. A future UI may surface these decisions, but no automatic retry or resume control is provided.


## Dashboard operator reconciliation

Select a task and inspect **Operator reconciliation** beneath its tool execution ledger. For each interrupted execution, the single local operator can record one immutable decision: confirmed completed, confirmed not executed, or unresolved. Add a concise investigation note. The UI confirms before submission and then displays the stored actor and timestamp. Reconciliation is audit-only: it does not alter the original execution state, resume a task, or replay an operation. Verify the relevant external system before recording a conclusion. This MVP has no authentication or multi-user identity; the actor label is a local single-operator attribution, not cryptographic proof of identity.


## Persistent action approval records

The API can create an approval request tied to a canonical SHA-256 digest of the exact JSON action payload, list requests, and record one terminal decision (`approved` or `rejected`). Requests expire after a bounded interval (30–3600 seconds; default 10 minutes). Credential-like payload keys are rejected. Decisions are immutable and audited. **This is an approval-record foundation only: it does not execute the action, and no current workflow adapter consumes approvals to authorize a side effect.** The app remains single-user/local-only without authentication; do not expose these endpoints to an untrusted network.

API examples:

```bash
curl -X POST http://localhost:8000/api/tasks/TASK_ID/approvals \
  -H 'Content-Type: application/json' \
  -d '{"action_type":"message.send","summary":"Send prepared message","payload":{"recipient":"person@example.test","body":"Hello"}}'

curl http://localhost:8000/api/tasks/TASK_ID/approvals
curl -X POST http://localhost:8000/api/tasks/TASK_ID/approvals/APPROVAL_ID/decision \
  -H 'Content-Type: application/json' \
  -d '{"decision":"rejected","note":"Please revise first"}'
```

Both create and decision responses state `action_executed: false`. An approval is bound to the canonical payload digest; changing the payload creates a different request and does not inherit the earlier decision.


## Operator approval review

Select a task and open **Pending approvals** in Task details. Expand **Inspect exact proposed payload** before deciding. Approve or reject records are bound to the stored payload digest and expire automatically; a decision is an audit record only and does not dispatch the action. The current application has no authenticated multi-user identity, no secure credential vault and no action executor connected to approvals. Keep the service bound to localhost and do not treat this single-user operator label as strong authentication.


## Approval payload integrity

Approval payloads are re-canonicalized and SHA-256 verified whenever an approval is inspected, listed, or decided. A corrupted or modified persisted payload fails closed: it cannot be approved, and its status remains unchanged. This detects accidental or unauthorized payload mutation relative to the stored digest; it is not a defense against an attacker who can modify both the payload and digest in the SQLite database. Protect the data directory with operating-system permissions and backups. No approved action is dispatched by this feature.


## Approval request quota

A task may have at most 100 approval records, including expired and decided records. Creation checks the quota and inserts under one SQLite `BEGIN IMMEDIATE` transaction, so concurrent submissions cannot race past the per-task limit. This bounds approval-list response growth and prevents unbounded approval-row creation for a single task. The limit is intentionally not reset when requests expire: operators should create a new task for a new approval batch. This is a local single-process SQLite safeguard, not a substitute for API authentication or database-level storage quotas.

Focused test:

```bash
python -m unittest discover -s tests -p 'test_approvals.py' -v
```



## SQLite concurrency note

The database switches to WAL mode during application database initialization, rather than issuing a journal-mode change on every short-lived connection. Connections use a 15-second busy timeout and enable foreign keys individually. This reduces avoidable journal-mode lock contention during concurrent dashboard reads and approval writes; it does not make multi-process or multi-replica use supported. The application remains a single-process deployment.

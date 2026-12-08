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
| Aggregate task tool-call budget | Implemented | Rejects batches that exceed remaining task budget; default 16, maximum 64 |
| SQLite task/event queue | Implemented | Single process/worker |
| Tool execution ledger UI | Implemented | Shows sanitized lifecycle, timestamps, result bytes and error codes; no raw arguments or execution tokens |\n| Operator reconciliation API | Implemented | Records one immutable decision for interrupted calls; never replays or changes execution state |
| Idempotent task submission | Implemented | Same key and payload reuse task |
| Startup recovery and bounded retries | Implemented | Model-backed workflows restart from beginning |
| Cooperative cancellation | Implemented | Between workflow/model operations |
| Workflow step checkpoints | Partial | Offline demo resumes completed steps; model-backed workflow resume is not wired yet |
| External research source retrieval | Implemented, opt-in | HTTPS only; exact host allowlist required; bounded response and timeout |
| External research citation-link validation | Implemented | Retains only exact URLs fetched during the task; appends source titles and SHA-256 digests; does not prove claim entailment |
| Isolated software engineering and review | Planned | No code execution tool |
| Browser automation, data analysis, email | Planned | No adapters exposed |
| Persistent action-bound approval records | Implemented | SQLite records bind exact canonical payload digest, expiry and immutable decision; recording a decision never executes the action |\n| Approval dashboard controls | Implemented | Inspect exact proposed payload; approve/reject pending records; no execution adapter is connected |\n| Secure settings and authenticated operators | Planned | No credential vault or multi-user authentication |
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


## Tool execution budgets\n\nThe workflow enforces both a per-response batch cap and an aggregate per-task cap. Defaults are 4 calls per model response and 16 calls per task (maximum configurable values: 8 and 64). A batch that would exceed the remaining task budget is rejected before any call in that batch executes. This bounds repeated model requests, not wall-clock duration or total tool output bytes; those have separate limits.\n\n## Tool execution budgets

The workflow enforces both a per-response batch cap and an aggregate per-task cap. Defaults are 4 calls per model response and 16 calls per task (maximum configurable values: 8 and 64). A batch that would exceed the remaining task budget is rejected before any call in that batch executes. This bounds repeated model requests, not wall-clock duration or total tool output bytes; those have separate limits.

## External research citation integrity

External research reports now pass through a deterministic citation-link check. Markdown links are retained only when their exact URL was fetched during the current task. The report also receives a source registry containing the retrieved title and SHA-256 digest. Unfetched citation links are converted to plain labels and flagged for manual sourcing.

This verifies source retrieval and link provenance only; it does **not** prove that every claim is entailed by the cited page. Claim-to-evidence-span validation remains planned.


## Research report rendering safety

Retrieved page titles are untrusted metadata. The report generator encodes Markdown metacharacters and percent-encodes parentheses in source-link destinations. Source URLs containing whitespace or control characters are rejected before retrieval. This protects report structure from hostile metadata but does not prove factual entailment between a cited page and a report claim.


## Research retrieval regression coverage

The research source-policy suite also covers two boundary cases: every redirect destination is validated before another request is made, and streamed response bytes are counted as received rather than trusting a server-provided Content-Length. Run the full test command above after installing dependencies. These tests are committed but were not executed in the latest repository-only maintenance session; do not interpret committed tests as passing tests.


## Durable task-wide tool budget

The aggregate tool-call budget is persisted in SQLite (tasks.tool_calls_used), not held only in worker memory. Before dispatching a model-generated batch, the worker reserves the entire batch atomically. Reservations survive retries and process restarts. If a process stops after reservation but before all calls execute, the unused portion remains charged; this conservative behavior prevents replay from resetting the budget. The default remains 16 calls per task (maximum configurable value 64), with a separate per-response limit.

Run the focused regression test with:

```bash
python -m unittest discover -s tests -p 'test_persistent_tool_budget.py' -v
```


## Durable tool execution ledger

Every model-requested tool call is recorded before dispatch with a task/round/index identity, tool name, canonical-arguments SHA-256, and lifecycle status. The API exposes sanitized records at `GET /api/tasks/{id}/tool-executions`; raw arguments, provider call IDs, and claim capabilities are not returned. A process restart marks calls that were already started as `interrupted` rather than silently replaying them. A retry cannot reuse the same logical position with different arguments.

This is conservative at the external-side-effect boundary: an interrupted operation has an uncertain outcome and requires inspection rather than automatic replay. Current built-in tools are read-only; future write-capable adapters must add explicit approval and adapter-level idempotency before use. The ledger records execution state, not proof that a remote operation did or did not take effect.

Run the focused ledger tests:

```bash
python -m unittest discover -s tests -p 'test_tool_execution_ledger.py' -v
```


## Inspecting tool executions

Select a task in the dashboard and inspect **Tool execution ledger** beneath its workflow steps. Each record shows the tool name, model round/call index, lifecycle status, timestamps, result byte count and a sanitized error code. Raw arguments, provider call IDs and execution capabilities are deliberately excluded. The same records are available from `GET /api/tasks/{id}/tool-executions`.

## Recovery after an uncertain tool execution

On startup, tasks interrupted before any tool call started may be requeued within the retry limit. If at least one tool call had started, its outcome is uncertain: the task is marked failed for operator inspection and is **not** automatically replayed. Inspect `GET /api/tasks/{id}/tool-executions` and any external system involved before submitting a replacement task. This avoids duplicate operations when a process stops after dispatch but before recording completion. It is intentionally safer than automatic recovery; the current UI does not yet provide a reconciliation or resume control.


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
curl -X POST http://localhost:8000/api/tasks/TASK_ID/approvals \\
  -H 'Content-Type: application/json' \\
  -d '{"action_type":"message.send","summary":"Send prepared message","payload":{"recipient":"person@example.test","body":"Hello"}}'

curl http://localhost:8000/api/tasks/TASK_ID/approvals
curl -X POST http://localhost:8000/api/tasks/TASK_ID/approvals/APPROVAL_ID/decision \\
  -H 'Content-Type: application/json' \\
  -d '{"decision":"rejected","note":"Please revise first"}'
```

Both create and decision responses state `action_executed: false`. An approval is bound to the canonical payload digest; changing the payload creates a different request and does not inherit the earlier decision.


## Operator approval review

Select a task and open **Pending approvals** in Task details. Expand **Inspect exact proposed payload** before deciding. Approve or reject records are bound to the stored payload digest and expire automatically; a decision is an audit record only and does not dispatch the action. The current application has no authenticated multi-user identity, no secure credential vault and no action executor connected to approvals. Keep the service bound to localhost and do not treat this single-user operator label as strong authentication.


## Approval payload integrity

Approval payloads are re-canonicalized and SHA-256 verified whenever an approval is inspected, listed, or decided. A corrupted or modified persisted payload fails closed: it cannot be approved, and its status remains unchanged. This detects accidental or unauthorized payload mutation relative to the stored digest; it is not a defense against an attacker who can modify both the payload and digest in the SQLite database. Protect the data directory with operating-system permissions and backups. No approved action is dispatched by this feature.

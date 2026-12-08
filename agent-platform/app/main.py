import asyncio
import hashlib
import json
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import approvals, db, reconciliation
from .demo import run_demo_task
from .provider import ModelProviderError, OpenAICompatibleLocalProvider
from .tools import ensure_workspace
from .worker import worker_loop

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).expanduser().resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_workspace()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db.init_db()
    reconciliation.init_reconciliation()
    approvals.init_approvals()
    db.recover_interrupted_tasks()
    stop = asyncio.Event()
    worker = asyncio.create_task(worker_loop(stop))
    yield
    stop.set()
    await worker


app = FastAPI(title="Local-first Agentic Workflow Platform", version="0.4.0", lifespan=lifespan)


class ReconciliationRequest(BaseModel):
    decision: Literal["confirmed_completed", "confirmed_not_executed", "unresolved"]
    note: str = Field(default="", max_length=1000)


class ApprovalRequest(BaseModel):
    action_type: str = Field(min_length=2, max_length=64)
    summary: str = Field(min_length=1, max_length=500)
    payload: dict
    ttl_seconds: int = Field(default=600, ge=30, le=3600)

class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=1000)

class TaskRequest(BaseModel):
    workflow: Literal["workspace_research", "document_draft", "external_research"] = "workspace_research"
    prompt: str = Field(min_length=8, max_length=12000)
    demo: bool = False


@app.get("/api/health")
async def health():
    if os.getenv("DEMO_MODE", "false").lower() == "true":
        return {"status": "ok", "mode": "offline-demo", "model_endpoint": "not_required"}
    provider = OpenAICompatibleLocalProvider()
    try:
        models = await provider.list_models()
        return {"status": "ok", "mode": "local-model", "model_endpoint": "reachable", "models": models, "configured_model": provider.model}
    except ModelProviderError as exc:
        return {"status": "degraded", "mode": "local-model", "model_endpoint": "unreachable", "detail": str(exc), "configured_model": provider.model}


@app.get("/api/models")
async def models():
    provider = OpenAICompatibleLocalProvider()
    try:
        return {"models": await provider.list_models(), "configured_model": provider.model}
    except ModelProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/tasks", status_code=202)
async def submit_task(request: TaskRequest,
                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=128)):
    if request.demo and request.workflow == "external_research":
        raise HTTPException(status_code=400, detail="External research requires the live model and allowlisted source retrieval; offline demo does not access the network.")
    if idempotency_key is not None and (not idempotency_key.strip() or len(idempotency_key) < 8):
        raise HTTPException(status_code=400, detail="Idempotency-Key must contain 8–128 non-whitespace characters")
    request_hash = hashlib.sha256(request.model_dump_json().encode("utf-8")).hexdigest()
    if idempotency_key:
        existing = db.get_task_by_idempotency(idempotency_key)
        if existing:
            if existing["request_hash"] != request_hash:
                raise HTTPException(status_code=409, detail="Idempotency-Key was already used with a different task payload")
            return {"id": existing["id"], "status": existing["status"], "mode": "offline-demo" if request.demo else "local-model", "reused": True}

    task_id = str(uuid.uuid4())
    provider = OpenAICompatibleLocalProvider()
    selected_model = "offline-demo" if request.demo else provider.model
    try:
        db.create_task(task_id, request.workflow, request.prompt, selected_model, idempotency_key, request_hash)
    except Exception:
        if idempotency_key:
            existing = db.get_task_by_idempotency(idempotency_key)
            if existing:
                if existing["request_hash"] != request_hash:
                    raise HTTPException(status_code=409, detail="Idempotency-Key was already used with a different task payload")
                return {"id": existing["id"], "status": existing["status"], "mode": "offline-demo" if request.demo else "local-model", "reused": True}
        raise
    db.add_event(task_id, "queued", f"Queued {request.workflow} ({'offline demo' if request.demo else 'local model'})")
    # Persistent worker claims this queued task from SQLite.
    return {"id": task_id, "status": "queued", "mode": "offline-demo" if request.demo else "local-model", "reused": False}


@app.get("/api/tasks")
async def tasks():
    return {"tasks": db.list_tasks()}


@app.get("/api/tasks/{task_id}/events")
async def task_events(task_id: str):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")

    async def stream():
        last_index = 0
        while True:
            record = db.get_task(task_id)
            if record is None:
                break
            for index, event in enumerate(record["events"], start=1):
                if index > last_index:
                    payload = json.dumps({"index": index, **event}, ensure_ascii=False)
                    yield f"id: {index}\nevent: progress\ndata: {payload}\n\n"
                    last_index = index
            if record["status"] in {"completed", "failed", "cancelled"}:
                yield f"event: terminal\ndata: {json.dumps({'status': record['status']})}\n\n"
                break
            yield ": keep-alive\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/tasks/{task_id}/cancel")
async def cancel_task(task_id: str):
    status = db.request_cancel(task_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"id": task_id, "status": status}


@app.get("/api/tasks/{task_id}/tool-executions")
async def task_tool_executions(task_id: str):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"executions": db.list_tool_executions(task_id)}


@app.get("/api/tasks/{task_id}/reconciliations")
async def task_reconciliations(task_id: str):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"reconciliations": reconciliation.list_reconciliations(task_id)}


@app.post("/api/tasks/{task_id}/tool-executions/{execution_id}/reconciliation", status_code=201)
async def reconcile_tool_execution(task_id: str, execution_id: str, request: ReconciliationRequest):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    try:
        record = reconciliation.record_reconciliation(
            task_id, execution_id, request.decision, request.note
        )
        return {"reconciliation": record, "replay_performed": False}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Tool execution not found") from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail="A different decision is already recorded") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/tasks/{task_id}/approvals")
async def task_approvals(task_id: str):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"approvals": approvals.list_approvals(task_id)}

@app.post("/api/tasks/{task_id}/approvals", status_code=201)
async def create_task_approval(task_id: str, request: ApprovalRequest):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    try:
        record = approvals.create_approval(task_id, request.action_type, request.summary, request.payload, request.ttl_seconds)
        return {"approval": record, "action_executed": False}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/api/tasks/{task_id}/approvals/{approval_id}/decision")
async def decide_task_approval(task_id: str, approval_id: str, request: ApprovalDecisionRequest):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    try:
        record = approvals.decide_approval(task_id, approval_id, request.decision, note=request.note)
        return {"approval": record, "action_executed": False}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Approval not found") from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get("/api/tasks/{task_id}/steps")
async def task_steps(task_id: str):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"steps": db.list_steps(task_id)}


@app.get("/api/tasks/{task_id}")
async def task(task_id: str):
    record = db.get_task(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return record


@app.get("/api/tasks/{task_id}/artifact")
async def artifact(task_id: str):
    record = db.get_task(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if record["status"] != "completed" or not record.get("artifact_path"):
        raise HTTPException(status_code=409, detail="Artifact is not ready")
    path = Path(record["artifact_path"]).resolve()
    reports_root = (DATA_DIR / "reports").resolve()
    if reports_root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(path, media_type="text/markdown", filename=f"agent-report-{task_id}.md")


@app.get("/")
async def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

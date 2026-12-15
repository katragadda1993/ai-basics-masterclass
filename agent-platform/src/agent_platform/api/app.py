"""HTTP API and minimal browser UI for the local-first agent foundation."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from agent_platform import __version__
from agent_platform.api.mcp_lifecycle import router as mcp_lifecycle_router
from agent_platform.api.mcp_routes import registry as mcp_registry
from agent_platform.api.mcp_routes import router as mcp_router
from agent_platform.api.mcp_ui import router as mcp_ui_router
from agent_platform.core.config import get_settings
from agent_platform.core.tasks import execute_prompt
from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.manager import MCPManager
from agent_platform.models.capabilities import ollama_profile
from agent_platform.models.ollama import OllamaProvider, ProviderError
from agent_platform.storage.sqlite import TaskStore

settings = get_settings()
if not settings.database_url.startswith("sqlite:///"):
    raise RuntimeError("This release supports local SQLite databases only.")
database_path = settings.database_url.removeprefix("sqlite:///")
store = TaskStore(database_path)
provider = OllamaProvider(settings)

@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Own MCP connections and approval persistence for the app lifetime."""
    catalog = CatalogCache()
    approval_store = SQLiteApprovalStore("data/mcp-approvals.db")
    host = MCPHost(catalog, approval_store=approval_store)
    manager = MCPManager(
        mcp_registry,
        workspace_root=Path.cwd().resolve(strict=True),
        allowed_commands=frozenset(v.strip() for v in settings.mcp_allowed_commands.split(",") if v.strip()),
        allowed_http_hosts=frozenset(v.strip().casefold() for v in settings.mcp_allowed_http_hosts.split(",") if v.strip()),
    )
    manager.bind_invocation(catalog, host)
    application.state.mcp_manager = manager
    try:
        yield
    finally:
        await manager.close()


app = FastAPI(
    title=settings.name,
    lifespan=lifespan,
    version=__version__,
    docs_url="/docs" if settings.env != "production" else None,
    redoc_url=None,
)

app.include_router(mcp_router)
app.include_router(mcp_lifecycle_router)
app.include_router(mcp_ui_router)


class HealthResponse(BaseModel):
    status: str
    version: str
    privacy_mode: str


class TaskRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)
    model: str = Field(min_length=1, max_length=200)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home() -> str:
    """Serve a compact UI without a frontend build chain."""

    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent Platform</title><style>
body{font:16px system-ui;max-width:900px;margin:40px auto;padding:0 18px;color:#202124}
textarea,select,button{font:inherit;padding:10px;width:100%;box-sizing:border-box;margin:8px 0}
textarea{min-height:150px}button{cursor:pointer;background:#202124;color:white;border:0;border-radius:6px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f4f4;padding:14px;border-radius:6px}
.task{border-top:1px solid #ddd;padding:12px 0}
</style></head><body><h1>Agent Platform</h1>
<p>Local-first model workspace. Requests go only to the configured loopback Ollama server.</p>
<label for="model">Local model</label><select id="model"><option>Loading models…</option></select>
<label for="prompt">Task prompt</label><textarea id="prompt" maxlength="20000" placeholder="Describe what you want the local model to do…"></textarea>
<button id="run">Run task</button><p id="status" role="status"></p><section id="result"></section>
<h2>Recent tasks</h2><section id="history"></section>
<script>
const $=id=>document.getElementById(id);
async function loadModels(){try{const r=await fetch('/v1/models');if(!r.ok)throw Error((await r.json()).detail||'Ollama unavailable');
const d=await r.json();$('model').replaceChildren(...d.models.map(m=>new Option(m,m)));
if(!d.models.length)$('status').textContent='No models found. Pull a model with Ollama first.';
}catch(e){$('model').replaceChildren(new Option('Ollama unavailable',''));$('status').textContent=e.message;}}
async function history(){const r=await fetch('/v1/tasks');if(!r.ok)return;const d=await r.json();$('history').replaceChildren(...d.tasks.map(t=>{const el=document.createElement('div');el.className='task';const h=document.createElement('strong');h.textContent=t.status+' · '+t.model;const p=document.createElement('p');p.textContent=t.prompt;el.append(h,p);if(t.response){const pre=document.createElement('pre');pre.textContent=t.response;el.append(pre);}if(t.error){const pre=document.createElement('pre');pre.textContent=t.error;el.append(pre);}return el;}));}
$('run').onclick=async()=>{const prompt=$('prompt').value.trim(),model=$('model').value;if(!prompt||!model){$('status').textContent='Enter a prompt and select an available model.';return;}
$('run').disabled=true;$('status').textContent='Running locally…';$('result').replaceChildren();
try{const r=await fetch('/v1/tasks',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({prompt,model})});const d=await r.json();if(!r.ok)throw Error(d.detail||'Task failed');
const pre=document.createElement('pre');pre.textContent=d.response||d.error||d.status;$('result').append(pre);$('status').textContent='Task '+d.status;
}catch(e){$('status').textContent=e.message;}finally{$('run').disabled=false;history();}};
loadModels();history();
</script></body></html>"""


@app.get("/health", response_model=HealthResponse, tags=["operations"])
def health() -> HealthResponse:
    """Report process health without contacting external services."""

    return HealthResponse(status="ok", version=__version__, privacy_mode=settings.privacy_mode)


@app.get("/v1/models", tags=["models"])
async def list_models() -> dict[str, list[str]]:
    """List models from the configured local Ollama server."""

    try:
        return {"models": await provider.list_models()}
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/v1/models/{model_id:path}/capabilities", tags=["models"])
async def inspect_model_capabilities(model_id: str) -> dict[str, object]:
    """Probe local Ollama metadata for an installed model; metadata is not a runtime guarantee."""
    if not model_id or len(model_id) > 200:
        raise HTTPException(status_code=400, detail="Invalid model identifier.")
    try:
        installed = await provider.list_models()
        if model_id not in installed:
            raise HTTPException(status_code=404, detail="Model is not installed in local Ollama.")
        payload = await provider.show_model(model_id)
        profile = ollama_profile(model_id, payload)
        result = profile.to_dict()
        result["profile_hash"] = profile.profile_hash
        return result
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Ollama returned invalid model metadata.") from exc


@app.post("/v1/tasks", tags=["tasks"])
async def create_task(request: TaskRequest) -> dict[str, Any]:
    """Run one prompt against a selected local model and persist its outcome."""

    result = await execute_prompt(store, provider, request.prompt, request.model)
    if result["status"] == "failed":
        raise HTTPException(status_code=502, detail=result["error"])
    return result


@app.get("/v1/tasks", tags=["tasks"])
def list_tasks(limit: int = Query(default=25, ge=1, le=100)) -> dict[str, list[dict[str, Any]]]:
    """List recent persisted tasks."""

    return {"tasks": store.list(limit)}


@app.get("/v1/tasks/{task_id}", tags=["tasks"])
def get_task(task_id: str) -> dict[str, Any]:
    """Fetch one persisted task."""

    result = store.get(task_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return result

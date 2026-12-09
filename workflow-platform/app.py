from __future__ import annotations
import json, os, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from provider import OllamaProvider, ProviderError

DB = Path(os.getenv("DATABASE_PATH", "./data/workflows.db"))
WORKSPACE = Path(os.getenv("WORKSPACE_PATH", "./workspace")).resolve()
MODE = os.getenv("APP_MODE", "demo")
app = FastAPI(title="Local Workflow Platform", version="0.1.0")

def now() -> str: return datetime.now(timezone.utc).isoformat()
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(DB, timeout=10); c.row_factory=sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, prompt TEXT NOT NULL,
      workflow TEXT NOT NULL, status TEXT NOT NULL, result TEXT, created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL, idempotency_key TEXT UNIQUE)""")
    c.execute("""CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,
      task_id TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL)""")
    c.commit(); return c

def event(c, tid, kind, detail):
    c.execute("INSERT INTO events(task_id,kind,detail,created_at) VALUES(?,?,?,?)",(tid,kind,detail,now()))
    c.commit()

@app.on_event("startup")
def startup():
    with connect() as c:
        # Interrupted work is visible and resumable, never silently marked complete.
        c.execute("UPDATE tasks SET status='queued',updated_at=? WHERE status='running'",(now(),))
        c.commit()

class GenerateIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)
    model: str = Field(min_length=1, max_length=128)

class TaskIn(BaseModel):
    prompt: str = Field(min_length=3, max_length=12000)
    workflow: str = "research"
    idempotency_key: str | None = Field(default=None, max_length=128)

@app.get("/providers/ollama/models")
def ollama_models():
    try:
        return {"provider":"ollama-local","models":OllamaProvider().models()}
    except ProviderError as exc:
        raise HTTPException(503, str(exc))

@app.get("/providers/ollama/status")
def ollama_status():
    try:
        return OllamaProvider().status()
    except ProviderError as exc:
        raise HTTPException(503, str(exc))

@app.post("/providers/ollama/generate")
def ollama_generate(body: GenerateIn):
    try:
        return {"provider":"ollama-local","model":body.model,"content":OllamaProvider().generate(body.prompt, body.model)}
    except ProviderError as exc:
        raise HTTPException(503, str(exc))

@app.get("/health")
def health():
    with connect() as c: c.execute("SELECT 1")
    return {"status":"ok","mode":MODE,"provider":"ollama" if MODE!="demo" else "demo"}

@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse("""<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'>
<title>Local Workflow Platform</title><style>body{font:16px system-ui;max-width:850px;margin:3rem auto;padding:0 1rem;background:#101827;color:#eef}textarea,select,button{font:inherit;padding:.7rem;border-radius:8px;margin:.4rem 0}textarea{width:98%;height:110px}button{cursor:pointer}pre{white-space:pre-wrap;background:#1d2a3d;padding:1rem;border-radius:8px}.muted{color:#aab}</style>
<h1>Local Workflow Platform</h1><p class=muted>Local-first task runner · demo mode is deterministic · consequential actions are not enabled.</p>
<select id=w><option value=research>Research report</option><option value=planning>Task planning</option></select><br>
<textarea id=p placeholder='Describe the outcome you want…'></textarea><br><button onclick=submitTask()>Run task</button>
<h2>Recent tasks</h2><div id=tasks></div><script>
async function submitTask(){let r=await fetch('/tasks',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({prompt:p.value,workflow:w.value})});let d=await r.json();if(!r.ok)alert(d.detail||'Failed');await refresh()}
async function refresh(){let r=await fetch('/tasks');let a=await r.json();tasks.innerHTML=a.map(x=>'<pre>'+x.id+' · '+x.status+'\n'+x.workflow+'\n'+(x.result||x.prompt)+'</pre>').join('')}
refresh();setInterval(refresh,2500)</script>""")

@app.post("/tasks", status_code=202)
def create_task(body: TaskIn):
    if body.workflow not in {"research","planning"}: raise HTTPException(400,"Workflow not available yet")
    with connect() as c:
        if body.idempotency_key:
            old=c.execute("SELECT * FROM tasks WHERE idempotency_key=?",(body.idempotency_key,)).fetchone()
            if old: return dict(old)
        tid=str(uuid.uuid4()); t=now()
        c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)",(tid,body.prompt,body.workflow,"queued",None,t,t,body.idempotency_key))
        event(c,tid,"queued","Task accepted")
        # Demo is intentionally transparent; no external calls or side effects.
        result = ("Research brief\n\nQuestion: "+body.prompt+"\n\nDemo mode: no external sources were queried. Configure a local provider and source adapter before treating this as research." if body.workflow=="research" else "Plan\n\n1. Clarify the desired outcome\n2. Break it into small steps\n3. Identify dependencies and risks\n4. Review completion criteria\n\nTask: "+body.prompt)
        c.execute("UPDATE tasks SET status='completed',result=?,updated_at=? WHERE id=?",(result,now(),tid))
        event(c,tid,"completed","Demo workflow completed without external actions")
        row=c.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone()
        return dict(row)

@app.get("/tasks")
def list_tasks():
    with connect() as c: return [dict(x) for x in c.execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT 100")]
@app.get("/tasks/{task_id}")
def get_task(task_id: str):
    with connect() as c:
        row=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
        if not row: raise HTTPException(404,"Task not found")
        events=[dict(x) for x in c.execute("SELECT kind,detail,created_at FROM events WHERE task_id=? ORDER BY id",(task_id,))]
        return {"task":dict(row),"events":events}

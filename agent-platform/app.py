"""Minimal local-first task dashboard. Python standard library only."""
from __future__ import annotations
import json, os, re, sqlite3, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("AGENT_DATA_DIR", ROOT / "data")).resolve()
DB = DATA / "agent-platform.sqlite3"
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8787"))
DEMO = os.environ.get("DEMO_MODE", "true").lower() == "true"
WORKFLOWS = {"research", "software", "data", "planning"}

def now():
    return datetime.now(timezone.utc).isoformat()

def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("PRAGMA foreign_keys=ON")
    return db

def initialize():
    with connect() as db:
        mode = db.execute("PRAGMA journal_mode").fetchone()[0]
        if str(mode).lower() != "wal":
            mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() != "wal":
            raise RuntimeError("SQLite WAL mode could not be enabled")
        db.execute("""CREATE TABLE IF NOT EXISTS tasks (
          id TEXT PRIMARY KEY, workflow TEXT NOT NULL, prompt TEXT NOT NULL,
          status TEXT NOT NULL, result TEXT, created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL, idempotency_key TEXT)""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
        if "idempotency_key" not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN idempotency_key TEXT")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS tasks_idempotency_key ON tasks(idempotency_key) WHERE idempotency_key IS NOT NULL")
        db.execute("""CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES tasks(id),
          kind TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL)""")

def event(db, task_id, kind, detail):
    db.execute("INSERT INTO events(task_id,kind,detail,created_at) VALUES(?,?,?,?)",
               (task_id, kind, detail, now()))

def run_demo(db, task_id, workflow, prompt):
    for kind, detail in [
      ("queued", "Task accepted and persisted."),
      ("planning", "Validated workflow and bounded input."),
      ("execution", "Demo adapter executed locally; no external side effects."),
      ("completed", "Demo result generated.")
    ]:
        event(db, task_id, kind, detail)
    result = {"title": "Local demo result", "workflow": workflow, "request": prompt,
      "summary": "Deterministic demonstration only; no live model or external tool was invoked.",
      "safety": "No network access or consequential actions were used."}
    db.execute("UPDATE tasks SET status='completed',result=?,updated_at=? WHERE id=?",
               (json.dumps(result), now(), task_id))

class Handler(BaseHTTPRequestHandler):
    server_version = "LocalAgentPlatform/0.3"
    def send_json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            try:
                with connect() as db:
                    db.execute("SELECT 1")
                self.send_json(200, {"ok": True, "demo_mode": DEMO, "database": "ready",
                                     "execution_enabled": False})
            except Exception:
                self.send_json(503, {"ok": False, "database": "unavailable"})
            return
        if path == "/api/tasks":
            with connect() as db:
                rows = db.execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT 100").fetchall()
            self.send_json(200, {"tasks": [dict(r) for r in rows]})
            return
        match = re.fullmatch(r"/api/tasks/([0-9a-f-]{36})", path)
        if match:
            with connect() as db:
                task = db.execute("SELECT * FROM tasks WHERE id=?", (match.group(1),)).fetchone()
                if task is None:
                    self.send_json(404, {"error": "task_not_found"}); return
                events = db.execute("SELECT kind,detail,created_at FROM events WHERE task_id=? ORDER BY id",
                                    (match.group(1),)).fetchall()
            item = dict(task)
            item["result"] = json.loads(item["result"]) if item["result"] else None
            self.send_json(200, {"task": item, "events": [dict(e) for e in events]})
            return
        if path == "/":
            body = (ROOT / "static" / "index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers(); self.wfile.write(body); return
        self.send_json(404, {"error": "not_found"})
    def do_POST(self):
        if urlparse(self.path).path != "/api/tasks":
            self.send_json(404, {"error": "not_found"}); return
        if not DEMO:
            self.send_json(503, {"error": "live_execution_not_configured",
              "message": "Live execution is disabled. Set DEMO_MODE=true for the deterministic local demo."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 2 or size > 16384:
                self.send_json(413, {"error": "body_size_must_be_2_to_16384_bytes"}); return
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                self.send_json(400, {"error": "json_object_required"}); return
            workflow, prompt = payload.get("workflow", "research"), payload.get("prompt", "")
            if workflow not in WORKFLOWS:
                self.send_json(400, {"error": "unsupported_workflow"}); return
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8000:
                self.send_json(400, {"error": "prompt_must_be_1_to_8000_characters"}); return
            prompt = prompt.strip()
            key = self.headers.get("Idempotency-Key")
            if key is not None and not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", key):
                self.send_json(400, {"error": "invalid_idempotency_key"}); return
            task_id, stamp = str(uuid.uuid4()), now()
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if key:
                    existing = db.execute("SELECT id,status,workflow,prompt FROM tasks WHERE idempotency_key=?", (key,)).fetchone()
                    if existing:
                        if existing["workflow"] != workflow or existing["prompt"] != prompt:
                            self.send_json(409, {"error": "idempotency_key_reused",
                              "message": "This key is already bound to a different workflow or prompt.",
                              "id": existing["id"]})
                            return
                        self.send_json(200, {"id": existing["id"], "status": existing["status"], "demo_mode": True, "idempotent_replay": True})
                        return
                db.execute("INSERT INTO tasks(id,workflow,prompt,status,created_at,updated_at,idempotency_key) VALUES(?,?,?,'running',?,?,?)",
                           (task_id, workflow, prompt, stamp, stamp, key))
                event(db, task_id, "accepted", "Task stored.")
                run_demo(db, task_id, workflow, prompt)
            self.send_json(201, {"id": task_id, "status": "completed", "demo_mode": True, "idempotent_replay": False})
        except (ValueError, json.JSONDecodeError):
            self.send_json(400, {"error": "invalid_json"})
        except Exception:
            self.send_json(500, {"error": "internal_error"})
    def log_message(self, fmt, *args):
        print("%s - %s" % (self.log_date_time_string(), fmt % args), flush=True)

if __name__ == "__main__":
    initialize()
    print(f"Local AgentPlatform listening on http://{HOST}:{PORT} (demo={DEMO})", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()

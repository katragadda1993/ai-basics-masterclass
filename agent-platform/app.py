"""Minimal local-first task dashboard. Python standard library only."""
from __future__ import annotations
import json, os, sqlite3, uuid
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
        mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() != "wal":
            raise RuntimeError("SQLite WAL mode could not be enabled")
        db.execute("""CREATE TABLE IF NOT EXISTS tasks (
          id TEXT PRIMARY KEY, workflow TEXT NOT NULL, prompt TEXT NOT NULL,
          status TEXT NOT NULL, result TEXT, created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES tasks(id),
          kind TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL)""")

def event(db, task_id, kind, detail):
    db.execute("INSERT INTO events(task_id,kind,detail,created_at) VALUES(?,?,?,?)",
               (task_id, kind, detail, now()))

def run_demo(db, task_id, workflow, prompt):
    # Deliberately deterministic: demo never calls a model or external service.
    steps = [
      ("queued", "Task accepted and persisted."),
      ("planning", "Validated workflow and bounded input."),
      ("execution", "Demo adapter executed locally; no external side effects."),
      ("completed", "Demo result generated.")
    ]
    for kind, detail in steps:
        event(db, task_id, kind, detail)
    result = {
      "title": "Local demo result",
      "workflow": workflow,
      "request": prompt,
      "summary": "This is a deterministic demonstration. Connect a model provider and workflow adapter to perform live work.",
      "safety": "No network access, external tools, or consequential actions were used."
    }
    db.execute("UPDATE tasks SET status='completed',result=?,updated_at=? WHERE id=?",
               (json.dumps(result), now(), task_id))

class Handler(BaseHTTPRequestHandler):
    server_version = "LocalAgentPlatform/0.1"
    def send_json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            try:
                with connect() as db:
                    db.execute("SELECT 1")
                self.send_json(200, {"ok": True, "demo_mode": DEMO, "database": "ready"})
            except Exception:
                self.send_json(503, {"ok": False, "database": "unavailable"})
            return
        if path == "/api/tasks":
            with connect() as db:
                rows = db.execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT 100").fetchall()
            self.send_json(200, {"tasks": [dict(r) for r in rows]})
            return
        if path == "/":
            body = (ROOT / "static" / "index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        self.send_json(404, {"error": "not_found"})
    def do_POST(self):
        if urlparse(self.path).path != "/api/tasks":
            self.send_json(404, {"error": "not_found"}); return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 2 or size > 16384:
                self.send_json(413, {"error": "body_size_must_be_2_to_16384_bytes"}); return
            payload = json.loads(self.rfile.read(size))
            workflow = payload.get("workflow", "research")
            prompt = payload.get("prompt", "")
            if workflow not in {"research", "software", "data", "planning"}:
                self.send_json(400, {"error": "unsupported_workflow"}); return
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8000:
                self.send_json(400, {"error": "prompt_must_be_1_to_8000_characters"}); return
            task_id, stamp = str(uuid.uuid4()), now()
            with connect() as db:
                db.execute("INSERT INTO tasks(id,workflow,prompt,status,created_at,updated_at) VALUES(?,?,?,'running',?,?)",
                           (task_id, workflow, prompt.strip(), stamp, stamp))
                event(db, task_id, "accepted", "Task stored.")
                if DEMO:
                    run_demo(db, task_id, workflow, prompt.strip())
            self.send_json(201, {"id": task_id, "status": "completed" if DEMO else "queued",
                                 "demo_mode": DEMO})
        except (ValueError, json.JSONDecodeError):
            self.send_json(400, {"error": "invalid_json"})
        except Exception:
            self.send_json(500, {"error": "internal_error"})
    def log_message(self, fmt, *args):
        print("%s - %s" % (self.log_date_time_string(), fmt % args), flush=True)

if __name__ == "__main__":
    initialize()
    print(f"Local Agent Platform listening on http://{HOST}:{PORT} (demo={DEMO})", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()

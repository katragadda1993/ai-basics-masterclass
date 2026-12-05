import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).expanduser().resolve()
DB_PATH = DATA_DIR / "agent_platform.sqlite3"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, workflow TEXT NOT NULL, prompt TEXT NOT NULL,
            status TEXT NOT NULL, model TEXT NOT NULL, result TEXT,
            artifact_path TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL REFERENCES tasks(id),
            event_type TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_events_task ON events(task_id, id);
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(tasks)")}
        if "idempotency_key" not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN idempotency_key TEXT")
        if "request_hash" not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN request_hash TEXT")
        if "attempts" not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0")
        if "cancel_requested" not in columns:
            db.execute("ALTER TABLE tasks ADD COLUMN cancel_requested INTEGER NOT NULL DEFAULT 0")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_idempotency ON tasks(idempotency_key) WHERE idempotency_key IS NOT NULL")
        db.execute("CREATE INDEX IF NOT EXISTS idx_tasks_queue ON tasks(status,created_at)")


def add_event(task_id: str, event_type: str, detail: str) -> None:
    with connect() as db:
        db.execute("INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
                   (task_id, event_type, detail, utc_now()))


def get_task_by_idempotency(key: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM tasks WHERE idempotency_key=?", (key,)).fetchone()
        return dict(row) if row else None


def create_task(task_id: str, workflow: str, prompt: str, model: str,
                idempotency_key: str | None = None, request_hash: str | None = None) -> None:
    now = utc_now()
    with connect() as db:
        db.execute("""INSERT INTO tasks(id,workflow,prompt,status,model,created_at,updated_at,idempotency_key,request_hash)
                      VALUES(?,?,?,?,?,?,?,?,?)""",
                   (task_id, workflow, prompt, "queued", model, now, now, idempotency_key, request_hash))


def update_task(task_id: str, **fields: Any) -> None:
    allowed = {"status", "result", "artifact_path", "error", "model"}
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    updates["updated_at"] = utc_now()
    assignments = ", ".join(f"{key}=?" for key in updates)
    with connect() as db:
        db.execute(f"UPDATE tasks SET {assignments} WHERE id=?", (*updates.values(), task_id))


def get_task(task_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["events"] = [dict(event) for event in db.execute(
            "SELECT event_type,detail,created_at FROM events WHERE task_id=? ORDER BY id", (task_id,)
        ).fetchall()]
        return data


def list_tasks(limit: int = 50) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

 
def recover_interrupted_tasks(max_attempts: int = 3) -> int:
    """Recover interrupted tasks without reviving cancellations or exhausted jobs."""
    now = utc_now()
    with connect() as db:
        rows = db.execute("SELECT id, attempts, cancel_requested FROM tasks WHERE status='running'").fetchall()
        for row in rows:
            if row["cancel_requested"]:
                status, detail = "cancelled", "Cancellation completed during startup recovery"
            elif row["attempts"] >= max_attempts:
                status, detail = "failed", "Retry limit reached after interrupted execution"
            else:
                status, detail = "queued", "Recovered after interrupted execution"
            db.execute("UPDATE tasks SET status=?, error=?, updated_at=? WHERE id=?",
                       (status, None if status == "queued" else detail, now, row["id"]))
            db.execute("INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
                       (row["id"], "recovery", detail, now))
        return len(rows)


def claim_next_task(max_attempts: int = 3) -> dict[str, Any] | None:
    """Atomically claim one queued task using an immediate SQLite transaction."""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM tasks WHERE status='queued' AND attempts < ? ORDER BY created_at LIMIT 1", (max_attempts,)).fetchone()
        if row is None:
            return None
        changed = db.execute("UPDATE tasks SET status='running', attempts=attempts+1, updated_at=? WHERE id=? AND status='queued'", (utc_now(), row["id"])).rowcount
        if changed != 1:
            return None
        task = dict(row)
        task["attempts"] = int(task.get("attempts", 0)) + 1
        return task


def fail_or_retry(task_id: str, error: str, max_attempts: int = 3) -> None:
    """Atomically apply cancellation precedence before retry/failure policy."""
    now = utc_now()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT attempts, cancel_requested, status FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        if row is None or row["status"] != "running":
            return
        if row["cancel_requested"]:
            status, event_type, detail = "cancelled", "cancelled", "Cancellation won race with retry/failure finalization"
            stored_error = "Task cancelled by user"
        else:
            status = "queued" if row["attempts"] < max_attempts else "failed"
            event_type = "retry" if status == "queued" else "failed"
            detail = "Worker retry scheduled" if status == "queued" else "Retry limit reached: " + error[:500]
            stored_error = error[:2000]
        db.execute(
            "UPDATE tasks SET status=?, error=?, updated_at=? WHERE id=? AND status='running'",
            (status, stored_error, now, task_id),
        )
        db.execute(
            "INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (task_id, event_type, detail, now),
        )


def request_cancel(task_id: str) -> str | None:
    """Request cooperative cancellation; queued tasks are cancelled immediately."""
    with connect() as db:
        row = db.execute("SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        status = row["status"]
        if status == "queued":
            db.execute("UPDATE tasks SET status='cancelled', updated_at=? WHERE id=?", (utc_now(), task_id))
            final = "cancelled"
        elif status == "running":
            db.execute("UPDATE tasks SET cancel_requested=1, updated_at=? WHERE id=?", (utc_now(), task_id))
            final = "cancelling"
        else:
            final = status
    add_event(task_id, "cancel_requested", "Cancellation requested by user")
    return final


def cancellation_requested(task_id: str) -> bool:
    with connect() as db:
        row = db.execute("SELECT cancel_requested FROM tasks WHERE id=?", (task_id,)).fetchone()
        return bool(row and row["cancel_requested"])

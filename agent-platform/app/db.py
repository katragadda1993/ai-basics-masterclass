import hashlib
import json
import os
import sqlite3
import uuid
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
    db.execute("PRAGMA busy_timeout=15000")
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
        # WAL mode is persistent for this database file. Set it once at startup,
        # not on every short-lived connection where it can contend with writers.
        mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() != "wal":
            raise RuntimeError(f"SQLite WAL mode unavailable (active mode: {mode})")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, workflow TEXT NOT NULL, prompt TEXT NOT NULL,
            status TEXT NOT NULL, model TEXT NOT NULL, result TEXT,
            artifact_path TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workflow_steps (
            task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            step_key TEXT NOT NULL, position INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending','running','completed','failed')),
            input_json TEXT, output_json TEXT, error TEXT, started_at TEXT,
            completed_at TEXT, updated_at TEXT NOT NULL,
            PRIMARY KEY(task_id, step_key), UNIQUE(task_id, position)
        );
        CREATE INDEX IF NOT EXISTS idx_workflow_steps_task ON workflow_steps(task_id, position);
        CREATE TABLE IF NOT EXISTS tool_executions (
            execution_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            tool_name TEXT NOT NULL,
            round_number INTEGER NOT NULL,
            call_index INTEGER NOT NULL,
            provider_call_id TEXT,
            arguments_sha256 TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL CHECK(status IN ('reserved','started','succeeded','failed','interrupted')),
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            result_bytes INTEGER,
            error_code TEXT,
            UNIQUE(task_id, round_number, call_index)
        );
        CREATE INDEX IF NOT EXISTS idx_tool_executions_task ON tool_executions(task_id, created_at);
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL REFERENCES tasks(id),
            event_type TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_events_task ON events(task_id, id);
        """)
        step_columns = {row["name"] for row in db.execute("PRAGMA table_info(workflow_steps)")}
        if "claim_token" not in step_columns:
            db.execute("ALTER TABLE workflow_steps ADD COLUMN claim_token TEXT")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(tasks)")}
        for name, declaration in (
            ("idempotency_key", "TEXT"),
            ("request_hash", "TEXT"),
            ("attempts", "INTEGER NOT NULL DEFAULT 0"),
            ("cancel_requested", "INTEGER NOT NULL DEFAULT 0"),
            ("tool_calls_used", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if name not in columns:
                db.execute(f"ALTER TABLE tasks ADD COLUMN {name} {declaration}")
        execution_columns = {row["name"] for row in db.execute("PRAGMA table_info(tool_executions)")}
        if "arguments_sha256" not in execution_columns:
            db.execute("ALTER TABLE tool_executions ADD COLUMN arguments_sha256 TEXT NOT NULL DEFAULT ''")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_idempotency ON tasks(idempotency_key) WHERE idempotency_key IS NOT NULL")
        db.execute("CREATE INDEX IF NOT EXISTS idx_tasks_queue ON tasks(status,created_at)")


def start_step(task_id: str, step_key: str, position: int, input_json: str | None = None) -> dict[str, Any]:
    """Atomically claim a step; return claimed=False if another run owns it or it is complete.

    A step's position and input are immutable across retries. This prevents a changed
    task payload from silently reusing an old checkpoint.
    """
    now = utc_now()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "INSERT OR IGNORE INTO workflow_steps(task_id,step_key,position,status,input_json,updated_at) VALUES(?,?,?,'pending',?,?)",
            (task_id, step_key, position, input_json, now),
        )
        row = db.execute(
            "SELECT * FROM workflow_steps WHERE task_id=? AND step_key=?", (task_id, step_key)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown task: {task_id}")
        if row["position"] != position or row["input_json"] != input_json:
            raise ValueError(f"Checkpoint identity mismatch for step '{step_key}'")
        token = str(uuid.uuid4())
        claimed = db.execute(
            "UPDATE workflow_steps SET status='running',started_at=COALESCE(started_at,?),updated_at=?,claim_token=? "
            "WHERE task_id=? AND step_key=? AND status IN ('pending','failed')",
            (now, now, token, task_id, step_key),
        ).rowcount == 1
        result = dict(db.execute(
            "SELECT * FROM workflow_steps WHERE task_id=? AND step_key=?", (task_id, step_key)
        ).fetchone())
        result["claimed"] = claimed
        result["claim_token"] = token if claimed else None
        return result


def complete_step(task_id: str, step_key: str, output_json: str, claim_token: str | None = None) -> bool:
    """Persist output only for the execution holding the current claim token."""
    now = utc_now()
    with connect() as db:
        changed = db.execute(
            "UPDATE workflow_steps SET status='completed',output_json=?,error=NULL,completed_at=?,updated_at=? "
            "WHERE task_id=? AND step_key=? AND status='running' AND claim_token=?",
            (output_json, now, now, task_id, step_key, claim_token),
        ).rowcount
        if changed:
            db.execute("INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
                       (task_id, "step_completed", step_key, now))
        return changed == 1


def fail_step(task_id: str, step_key: str, error: str, claim_token: str | None = None) -> bool:
    now = utc_now()
    with connect() as db:
        changed = db.execute(
            "UPDATE workflow_steps SET status='failed',error=?,updated_at=? "
            "WHERE task_id=? AND step_key=? AND status='running' AND claim_token=?",
            (error[:2000], now, task_id, step_key, claim_token),
        ).rowcount
        return changed == 1

def list_steps(task_id: str) -> list[dict[str, Any]]:
    with connect() as db:
        steps = [dict(row) for row in db.execute(
            "SELECT * FROM workflow_steps WHERE task_id=? ORDER BY position", (task_id,)
        ).fetchall()]
        # Claim tokens are execution capabilities; never expose them through inspection APIs.
        for step in steps:
            step.pop("claim_token", None)
        return steps

def reset_interrupted_steps(task_id: str) -> int:
    now = utc_now()
    with connect() as db:
        return db.execute(
            "UPDATE workflow_steps SET status='pending',claim_token=NULL,updated_at=? WHERE task_id=? AND status='running'",
            (now, task_id),
        ).rowcount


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
        return [dict(row) for row in db.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()]


def recover_interrupted_tasks(max_attempts: int = 3) -> int:
    now = utc_now()
    with connect() as db:
        rows = db.execute("SELECT id, attempts, cancel_requested FROM tasks WHERE status='running'").fetchall()
        for row in rows:
            # Any started tool call has an uncertain outcome after process death.
            # Mark it interrupted and require operator inspection; replaying the
            # workflow from its beginning could duplicate an external operation.
            interrupted = db.execute(
                "UPDATE tool_executions SET status='interrupted',finished_at=?,error_code='worker_interrupted' WHERE task_id=? AND status='started'",
                (now, row["id"]),
            ).rowcount
            if row["cancel_requested"]:
                status, detail = "cancelled", "Cancellation completed during startup recovery"
            elif interrupted:
                status, detail = "failed", "Execution outcome uncertain; inspect interrupted tool calls before creating a new task"
            elif row["attempts"] >= max_attempts:
                status, detail = "failed", "Retry limit reached after interrupted execution"
            else:
                status, detail = "queued", "Recovered before any tool execution started"
            db.execute("UPDATE tasks SET status=?, error=?, updated_at=? WHERE id=?",
                       (status, None if status == "queued" else detail, now, row["id"]))
            if status == "queued":
                db.execute("UPDATE workflow_steps SET status='pending',updated_at=? WHERE task_id=? AND status='running'",
                           (now, row["id"]))
            db.execute("INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
                       (row["id"], "recovery", detail, now))
        return len(rows)


def claim_next_task(max_attempts: int = 3) -> dict[str, Any] | None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM tasks WHERE status='queued' AND attempts < ? ORDER BY created_at LIMIT ?",
                         (max_attempts, 1)).fetchone()
        if row is None:
            return None
        changed = db.execute(
            "UPDATE tasks SET status='running', attempts=attempts+1, updated_at=? WHERE id=? AND status='queued'",
            (utc_now(), row["id"]),
        ).rowcount
        if changed != 1:
            return None
        task = dict(row)
        task["attempts"] = int(task.get("attempts", 0)) + 1
        return task


def fail_or_retry(task_id: str, error: str, max_attempts: int = 3) -> None:
    now = utc_now()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT attempts, cancel_requested, status FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None or row["status"] != "running":
            return
        if row["cancel_requested"]:
            status, event_type = "cancelled", "cancelled"
            detail, stored_error = "Cancellation won race with retry/failure finalization", "Task cancelled by user"
        else:
            # Once any tool call has left the reserved state, its effects may be
            # uncertain. Do not restart the model loop and risk repeating it.
            dispatched = db.execute(
                "SELECT COUNT(*) FROM tool_executions WHERE task_id=? AND status IN ('started','succeeded','failed','interrupted')",
                (task_id,),
            ).fetchone()[0]
            if dispatched:
                status, event_type = "failed", "failed"
                detail = "Workflow stopped after tool dispatch; inspect the execution ledger before retrying"
            else:
                status = "queued" if row["attempts"] < max_attempts else "failed"
                event_type = "retry" if status == "queued" else "failed"
                detail = "Worker retry scheduled before tool dispatch" if status == "queued" else "Retry limit reached before tool dispatch"
            stored_error = "Workflow attempt failed. Inspect the execution ledger and protected local server logs for details."
        db.execute("UPDATE tasks SET status=?, error=?, updated_at=? WHERE id=? AND status='running'",
                   (status, stored_error, now, task_id))
        db.execute("INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
                   (task_id, event_type, detail, now))


def request_cancel(task_id: str) -> str | None:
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



def reserve_tool_executions(task_id: str, calls: list[dict[str, Any]], round_number: int) -> list[str]:
    """Persist an entire model tool batch before dispatch; stable round/index keys prevent duplicate reservations."""
    if not isinstance(calls, list) or isinstance(round_number, bool) or not isinstance(round_number, int) or round_number < 0:
        raise ValueError("Invalid tool execution batch")
    now = utc_now()
    ids: list[str] = []
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        for index, call in enumerate(calls):
            function = call.get("function") if isinstance(call, dict) else None
            name = function.get("name") if isinstance(function, dict) else None
            if not isinstance(name, str) or not name:
                raise ValueError("Tool call is missing a valid function name")
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                canonical_arguments = arguments
            else:
                canonical_arguments = json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            arguments_sha256 = hashlib.sha256(canonical_arguments.encode("utf-8")).hexdigest()
            existing = db.execute(
                "SELECT execution_id,tool_name,status,arguments_sha256 FROM tool_executions WHERE task_id=? AND round_number=? AND call_index=?",
                (task_id, round_number, index),
            ).fetchone()
            if existing:
                if existing["tool_name"] != name or existing["arguments_sha256"] != arguments_sha256:
                    raise ValueError("Tool execution identity mismatch")
                if existing["status"] in ("succeeded", "started", "interrupted"):
                    raise ValueError("Tool execution already dispatched or completed")
                ids.append(existing["execution_id"])
                continue
            execution_id = str(uuid.uuid4())
            db.execute(
                """INSERT INTO tool_executions
                   (execution_id,task_id,tool_name,round_number,call_index,provider_call_id,arguments_sha256,status,created_at)
                   VALUES(?,?,?,?,?,?,?,'reserved',?)""",
                (execution_id, task_id, name, round_number, index, call.get("id"), arguments_sha256, now),
            )
            ids.append(execution_id)
        db.execute(
            "INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (task_id, "tool_batch_reserved", f"Reserved {len(calls)} tool execution records", now),
        )
    return ids


def transition_tool_execution(execution_id: str, status: str, *, result_bytes: int | None = None, error_code: str | None = None) -> bool:
    """Enforce one-way execution transitions; started calls are never silently replayed."""
    allowed = {"started": ("reserved",), "succeeded": ("started",), "failed": ("started",)}
    if status not in allowed:
        raise ValueError("Unsupported tool execution transition")
    now = utc_now()
    with connect() as db:
        changed = db.execute(
            f"""UPDATE tool_executions SET status=?, started_at=CASE WHEN ?='started' THEN ? ELSE started_at END,
                finished_at=CASE WHEN ? IN ('succeeded','failed') THEN ? ELSE finished_at END,
                result_bytes=?,error_code=?
                WHERE execution_id=? AND status IN ({','.join('?' for _ in allowed[status])})""",
            (status, status, now, status, now, result_bytes, error_code, execution_id, *allowed[status]),
        ).rowcount
        return changed == 1


def interrupt_started_tool_executions(task_id: str) -> int:
    """Mark uncertain in-flight calls after restart; never automatically replay them."""
    now = utc_now()
    with connect() as db:
        return db.execute(
            "UPDATE tool_executions SET status='interrupted',finished_at=?,error_code='worker_interrupted' WHERE task_id=? AND status='started'",
            (now, task_id),
        ).rowcount


def list_tool_executions(task_id: str) -> list[dict[str, Any]]:
    with connect() as db:
        return [dict(row) for row in db.execute(
            """SELECT execution_id,task_id,tool_name,round_number,call_index,status,created_at,
                      started_at,finished_at,result_bytes,error_code
               FROM tool_executions WHERE task_id=? ORDER BY round_number,call_index""",
            (task_id,),
        ).fetchall()]


def reserve_tool_call_budget(task_id: str, requested: int, limit: int) -> int:
    """Durably reserve a whole tool batch against the task-wide budget.

    Reservations survive worker retries and process restarts. A batch is
    all-or-nothing; after a crash, reserved calls remain charged deliberately
    so replay cannot reset the safety budget or duplicate unbounded work.
    """
    if isinstance(requested, bool) or not isinstance(requested, int) or requested < 0:
        raise ValueError("Requested tool-call count must be a non-negative integer")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Tool-call limit must be a positive integer")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT tool_calls_used FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown task: {task_id}")
        used = int(row["tool_calls_used"])
        if used + requested > limit:
            raise ValueError(
                f"Task tool-call budget exceeded: {used + requested} requested; limit is {limit}"
            )
        if requested:
            db.execute(
                "UPDATE tasks SET tool_calls_used=tool_calls_used+?,updated_at=? WHERE id=?",
                (requested, utc_now(), task_id),
            )
            db.execute(
                "INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
                (task_id, "tool_budget_reserved", f"Reserved {requested} tool calls ({used + requested}/{limit})", utc_now()),
            )
        return used + requested

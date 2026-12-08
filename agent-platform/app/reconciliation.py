"""Operator reconciliation records for uncertain tool outcomes.

A reconciliation is an audit decision only. It never changes an execution's
lifecycle state and never dispatches or replays a tool operation.
"""
from __future__ import annotations

from typing import Any

from . import db

DECISIONS = {"confirmed_completed", "confirmed_not_executed", "unresolved"}


def init_reconciliation() -> None:
    with db.connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS tool_reconciliations (
            reconciliation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            execution_id TEXT NOT NULL UNIQUE REFERENCES tool_executions(execution_id),
            decision TEXT NOT NULL CHECK(decision IN ('confirmed_completed','confirmed_not_executed','unresolved')),
            note TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_reconciliations_execution
            ON tool_reconciliations(execution_id);
        """)


def record_reconciliation(task_id: str, execution_id: str, decision: str,
                          note: str = "") -> dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError("Unsupported reconciliation decision")
    if not isinstance(note, str) or len(note) > 1000:
        raise ValueError("Reconciliation note must be at most 1000 characters")
    now = db.utc_now()
    with db.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        execution = conn.execute(
            "SELECT status FROM tool_executions WHERE execution_id=? AND task_id=?",
            (execution_id, task_id),
        ).fetchone()
        if execution is None:
            raise KeyError("Tool execution not found")
        if execution["status"] != "interrupted":
            raise ValueError("Only interrupted executions can be reconciled")
        existing = conn.execute(
            "SELECT * FROM tool_reconciliations WHERE execution_id=?", (execution_id,)
        ).fetchone()
        if existing:
            if existing["decision"] != decision or existing["note"] != note:
                raise FileExistsError("A different reconciliation decision already exists")
            return dict(existing)
        conn.execute(
            """INSERT INTO tool_reconciliations
               (execution_id,decision,note,actor,created_at)
               VALUES(?,?,?,?,?)""",
            (execution_id, decision, note, "local_operator", now),
        )
        conn.execute(
            "INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (task_id, "tool_reconciled",
             f"Operator recorded {decision} for execution {execution_id}", now),
        )
        row = conn.execute(
            "SELECT * FROM tool_reconciliations WHERE execution_id=?", (execution_id,)
        ).fetchone()
        return dict(row)


def list_reconciliations(task_id: str) -> list[dict[str, Any]]:
    with db.connect() as conn:
        return [dict(row) for row in conn.execute(
            """SELECT r.reconciliation_id,r.execution_id,r.decision,r.note,r.actor,r.created_at
               FROM tool_reconciliations r
               JOIN tool_executions e ON e.execution_id=r.execution_id
               WHERE e.task_id=? ORDER BY r.reconciliation_id""",
            (task_id,),
        ).fetchall()]

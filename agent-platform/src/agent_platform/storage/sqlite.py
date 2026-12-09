"""Small SQLite task store; all SQL is parameterized and schema setup is idempotent."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any
from uuid import uuid4


class TaskStore:
    """Persist task lifecycle and results in a local SQLite database."""

    def __init__(self, database_path: str) -> None:
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def _initialize(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    model TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('running','succeeded','failed')),
                    response TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_created_at ON tasks(created_at DESC)"
            )

    def create(self, prompt: str, model: str) -> dict[str, Any]:
        task_id = str(uuid4())
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "INSERT INTO tasks(id,prompt,model,status) VALUES(?,?,?,'running')",
                (task_id, prompt, model),
            )
        task = self.get(task_id)
        assert task is not None
        return task

    def finish(self, task_id: str, response: str) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """UPDATE tasks SET status='succeeded', response=?, error=NULL,
                   updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (response, task_id),
            )

    def fail(self, task_id: str, error: str) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """UPDATE tasks SET status='failed', error=?,
                   updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (error[:1000], task_id),
            )

    def get(self, task_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

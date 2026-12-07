import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sqlite3
from pathlib import Path
from unittest.mock import patch

from app import db


class PersistentToolBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "budget.sqlite3"),
        ]
        for item in self.patches:
            item.start()
        db.init_db()
        db.create_task("budget-task", "workspace_research", "Summarize the workspace files", "local")

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_budget_persists_across_attempts(self):
        self.assertEqual(db.reserve_tool_call_budget("budget-task", 3, 5), 3)
        # Simulate a worker retry: the durable task counter is not reset.
        self.assertEqual(db.reserve_tool_call_budget("budget-task", 2, 5), 5)
        with self.assertRaisesRegex(ValueError, "Task tool-call budget exceeded"):
            db.reserve_tool_call_budget("budget-task", 1, 5)
        self.assertEqual(db.get_task("budget-task")["tool_calls_used"], 5)

    def test_oversized_batch_is_all_or_nothing(self):
        db.reserve_tool_call_budget("budget-task", 3, 4)
        with self.assertRaises(ValueError):
            db.reserve_tool_call_budget("budget-task", 2, 4)
        self.assertEqual(db.get_task("budget-task")["tool_calls_used"], 3)

    def test_invalid_reservation_does_not_change_counter(self):
        for requested in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                db.reserve_tool_call_budget("budget-task", requested, 4)
        self.assertEqual(db.get_task("budget-task")["tool_calls_used"], 0)

    def test_concurrent_reservations_never_exceed_limit(self):
        barrier = Barrier(8)

        def reserve_one(_):
            barrier.wait()
            try:
                db.reserve_tool_call_budget("budget-task", 1, 3)
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(reserve_one, range(8)))

        self.assertEqual(sum(outcomes), 3)
        self.assertEqual(db.get_task("budget-task")["tool_calls_used"], 3)

    def test_legacy_database_migration_adds_budget_without_losing_tasks(self):
        legacy_path = Path(self.temp.name) / "legacy.sqlite3"
        with sqlite3.connect(legacy_path) as legacy:
            legacy.execute("""
                CREATE TABLE tasks (
                    id TEXT PRIMARY KEY, workflow TEXT NOT NULL, prompt TEXT NOT NULL,
                    status TEXT NOT NULL, model TEXT NOT NULL, result TEXT,
                    artifact_path TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                )
            """)
            legacy.execute(
                "INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("legacy-task", "workspace_research", "existing prompt", "queued",
                 "local", None, None, None, "2026-01-01T00:00:00+00:00",
                 "2026-01-01T00:00:00+00:00"),
            )

        with patch.object(db, "DB_PATH", legacy_path):
            db.init_db()
            with db.connect() as migrated:
                row = migrated.execute(
                    "SELECT prompt,tool_calls_used FROM tasks WHERE id='legacy-task'"
                ).fetchone()

        self.assertEqual(row["prompt"], "existing prompt")
        self.assertEqual(row["tool_calls_used"], 0)

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(KeyError):
            db.reserve_tool_call_budget("missing", 1, 4)


if __name__ == "__main__":
    unittest.main()

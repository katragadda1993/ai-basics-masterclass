import tempfile
import unittest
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

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(KeyError):
            db.reserve_tool_call_budget("missing", 1, 4)


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, reconciliation


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "reconciliation.sqlite3"),
        ]
        for item in self.patches:
            item.start()
        db.init_db()
        reconciliation.init_reconciliation()
        db.create_task("task-r", "workspace_research", "Inspect files", "local")
        call = [{"id": "c1", "function": {"name": "read_workspace_file", "arguments": {"path": "a.md"}}}]
        self.execution_id = db.reserve_tool_executions("task-r", call, 0)[0]
        db.transition_tool_execution(self.execution_id, "started")
        db.interrupt_started_tool_executions("task-r")

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_records_decision_without_changing_execution_state(self):
        row = reconciliation.record_reconciliation(
            "task-r", self.execution_id, "confirmed_completed", "Checked destination manually"
        )
        self.assertEqual(row["decision"], "confirmed_completed")
        self.assertEqual(db.list_tool_executions("task-r")[0]["status"], "interrupted")
        self.assertEqual(len(reconciliation.list_reconciliations("task-r")), 1)

    def test_identical_submission_is_idempotent(self):
        first = reconciliation.record_reconciliation("task-r", self.execution_id, "unresolved", "")
        second = reconciliation.record_reconciliation("task-r", self.execution_id, "unresolved", "")
        self.assertEqual(first["reconciliation_id"], second["reconciliation_id"])

    def test_conflicting_decision_is_rejected(self):
        reconciliation.record_reconciliation("task-r", self.execution_id, "unresolved", "")
        with self.assertRaises(FileExistsError):
            reconciliation.record_reconciliation("task-r", self.execution_id, "confirmed_not_executed", "")

    def test_non_interrupted_execution_cannot_be_reconciled(self):
        with db.connect() as conn:
            conn.execute("UPDATE tool_executions SET status='failed' WHERE execution_id=?", (self.execution_id,))
        with self.assertRaises(ValueError):
            reconciliation.record_reconciliation("task-r", self.execution_id, "unresolved", "")

    def test_unknown_execution_and_invalid_decision_are_rejected(self):
        with self.assertRaises(KeyError):
            reconciliation.record_reconciliation("task-r", "missing", "unresolved", "")
        with self.assertRaises(ValueError):
            reconciliation.record_reconciliation("task-r", self.execution_id, "replay", "")


if __name__ == "__main__":
    unittest.main()

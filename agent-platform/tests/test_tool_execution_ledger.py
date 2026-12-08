import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db


class ToolExecutionLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "ledger.sqlite3"),
        ]
        for item in self.patches:
            item.start()
        db.init_db()
        db.create_task("ledger-task", "workspace_research", "Summarize files", "local")

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def batch(self):
        return [
            {"id": "call-1", "function": {"name": "list_workspace_files"}},
            {"id": "call-2", "function": {"name": "read_workspace_file"}},
        ]

    def test_batch_is_recorded_before_dispatch_and_transitions(self):
        ids = db.reserve_tool_executions("ledger-task", self.batch(), 0)
        self.assertEqual(len(ids), 2)
        rows = db.list_tool_executions("ledger-task")
        self.assertEqual([row["status"] for row in rows], ["reserved", "reserved"])
        self.assertTrue(db.transition_tool_execution(ids[0], "started"))
        self.assertTrue(db.transition_tool_execution(ids[0], "succeeded", result_bytes=42))
        self.assertFalse(db.transition_tool_execution(ids[0], "started"))
        row = db.list_tool_executions("ledger-task")[0]
        self.assertEqual(row["status"], "succeeded")
        self.assertEqual(row["result_bytes"], 42)

    def test_started_execution_is_interrupted_on_recovery_and_not_replayable(self):
        ids = db.reserve_tool_executions("ledger-task", self.batch()[:1], 0)
        self.assertTrue(db.transition_tool_execution(ids[0], "started"))
        db.update_task("ledger-task", status="running")
        db.recover_interrupted_tasks()
        row = db.list_tool_executions("ledger-task")[0]
        self.assertEqual(row["status"], "interrupted")
        with self.assertRaises(ValueError):
            db.reserve_tool_executions("ledger-task", self.batch()[:1], 0)

    def test_task_with_uncertain_started_call_is_not_automatically_requeued(self):
        ids = db.reserve_tool_executions("ledger-task", self.batch()[:1], 0)
        self.assertTrue(db.transition_tool_execution(ids[0], "started"))
        db.update_task("ledger-task", status="running")
        self.assertEqual(db.recover_interrupted_tasks(), 1)
        task = db.get_task("ledger-task")
        self.assertEqual(task["status"], "failed")
        self.assertIn("outcome uncertain", task["error"])
        self.assertEqual(db.list_tool_executions("ledger-task")[0]["status"], "interrupted")

    def test_task_without_started_tool_call_can_be_requeued(self):
        db.update_task("ledger-task", status="running")
        self.assertEqual(db.recover_interrupted_tasks(), 1)
        self.assertEqual(db.get_task("ledger-task")["status"], "queued")

    def test_reserved_but_not_started_execution_can_be_claimed_once(self):
        ids = db.reserve_tool_executions("ledger-task", self.batch()[:1], 0)
        self.assertTrue(db.transition_tool_execution(ids[0], "started"))
        self.assertFalse(db.transition_tool_execution(ids[0], "started"))

    def test_retry_cannot_rebind_execution_identity_to_new_arguments(self):
        original = [{"id": "call-1", "function": {"name": "read_workspace_file", "arguments": {"path": "notes.md"}}}]
        changed = [{"id": "call-1", "function": {"name": "read_workspace_file", "arguments": {"path": "../outside.txt"}}}]
        db.reserve_tool_executions("ledger-task", original, 2)
        with self.assertRaises(ValueError):
            db.reserve_tool_executions("ledger-task", changed, 2)

    def test_worker_failure_after_tool_dispatch_is_not_retried(self):
        ids = db.reserve_tool_executions("ledger-task", self.batch()[:1], 0)
        self.assertTrue(db.transition_tool_execution(ids[0], "started"))
        self.assertTrue(db.transition_tool_execution(ids[0], "failed", error_code="tool_error"))
        db.update_task("ledger-task", status="running")
        db.fail_or_retry("ledger-task", "transient-looking failure", max_attempts=3)
        task = db.get_task("ledger-task")
        self.assertEqual(task["status"], "failed")
        self.assertIn("inspect the execution ledger", task["error"])
        self.assertEqual(db.list_tool_executions("ledger-task")[0]["status"], "failed")

    def test_worker_failure_before_tool_dispatch_can_retry(self):
        db.update_task("ledger-task", status="running")
        db.fail_or_retry("ledger-task", "provider unavailable", max_attempts=3)
        self.assertEqual(db.get_task("ledger-task")["status"], "queued")

    def test_unknown_task_batch_is_rejected(self):
        with self.assertRaises(Exception):
            db.reserve_tool_executions("missing", self.batch(), 0)



    def test_worker_failure_after_successful_tool_is_not_retried(self):
        ids = db.reserve_tool_executions("ledger-task", self.batch()[:1], 0)
        self.assertTrue(db.transition_tool_execution(ids[0], "started"))
        self.assertTrue(db.transition_tool_execution(ids[0], "succeeded", result_bytes=12))
        db.update_task("ledger-task", status="running")
        db.fail_or_retry("ledger-task", "later workflow step failed", max_attempts=3)
        task = db.get_task("ledger-task")
        self.assertEqual(task["status"], "failed")
        self.assertIn("inspect the execution ledger", task["error"])
        self.assertEqual(db.list_tool_executions("ledger-task")[0]["status"], "succeeded")

    def test_cancellation_wins_over_worker_retry_finalization(self):
        db.update_task("ledger-task", status="running")
        with db.connect() as conn:
            conn.execute("UPDATE tasks SET cancel_requested=1 WHERE id='ledger-task'")
        db.fail_or_retry("ledger-task", "provider unavailable", max_attempts=3)
        task = db.get_task("ledger-task")
        self.assertEqual(task["status"], "cancelled")
        self.assertEqual(task["error"], "Task cancelled by user")
        self.assertFalse(any(event["event_type"] == "retry" for event in task["events"]))


if __name__ == "__main__":
    unittest.main()

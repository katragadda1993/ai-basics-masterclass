import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db


class DurableQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [patch.object(db, "DATA_DIR", root), patch.object(db, "DB_PATH", root / "queue.sqlite3")]
        for p in self.patches: p.start()
        db.init_db()

    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        self.temp.cleanup()

    def test_claim_is_atomic_and_increments_attempts(self):
        db.create_task("task-1", "workspace_research", "Summarize these files please", "offline-demo")
        task = db.claim_next_task(3)
        self.assertEqual(task["id"], "task-1")
        self.assertEqual(task["attempts"], 1)
        self.assertIsNone(db.claim_next_task(3))

    def test_running_task_is_requeued_after_restart(self):
        db.create_task("task-2", "workspace_research", "Summarize these files please", "offline-demo")
        db.claim_next_task(3)
        self.assertEqual(db.recover_interrupted_tasks(), 1)
        self.assertEqual(db.get_task("task-2")["status"], "queued")
        self.assertEqual(db.claim_next_task(3)["attempts"], 2)

    def test_recovery_cancels_requested_task(self):
        db.create_task("task-3", "workspace_research", "Summarize these files please", "offline-demo")
        db.claim_next_task(3)
        with db.connect() as conn:
            conn.execute("UPDATE tasks SET cancel_requested=1 WHERE id='task-3'")
        self.assertEqual(db.recover_interrupted_tasks(3), 1)
        self.assertEqual(db.get_task("task-3")["status"], "cancelled")

    def test_recovery_fails_task_that_exhausted_attempts(self):
        db.create_task("task-4", "workspace_research", "Summarize these files please", "offline-demo")
        db.claim_next_task(1)
        self.assertEqual(db.recover_interrupted_tasks(1), 1)
        self.assertEqual(db.get_task("task-4")["status"], "failed")

    def test_cancellation_wins_atomically_during_retry_finalization(self):
        db.create_task("task-5", "workspace_research", "Summarize these files please", "offline-demo")
        db.claim_next_task(3)
        with db.connect() as conn:
            conn.execute("UPDATE tasks SET cancel_requested=1 WHERE id='task-5'")
        db.fail_or_retry("task-5", "simulated timeout", 3)
        task = db.get_task("task-5")
        self.assertEqual(task["status"], "cancelled")
        self.assertEqual(task["error"], "Task cancelled by user")
        self.assertEqual(task["events"][-1]["event_type"], "cancelled")

    def test_retry_finalization_does_not_reopen_terminal_task(self):
        db.create_task("task-6", "workspace_research", "Summarize these files please", "offline-demo")
        db.claim_next_task(3)
        db.update_task("task-6", status="cancelled")
        db.fail_or_retry("task-6", "late timeout", 3)
        self.assertEqual(db.get_task("task-6")["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()

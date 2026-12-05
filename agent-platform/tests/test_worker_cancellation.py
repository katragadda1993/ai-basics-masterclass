import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, worker


class WorkerCancellationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "worker.sqlite3"),
            patch.object(worker, "TASK_TIMEOUT_SECONDS", 10),
            patch.object(worker, "MAX_ATTEMPTS", 3),
        ]
        for item in self.patches:
            item.start()
        db.init_db()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    async def test_timeout_with_pending_cancellation_is_terminal_not_retried(self):
        db.create_task("timeout-cancel", "workspace_research", "Summarize these files", "offline-demo")
        async def timeout_after_cancel(*args):
            db.request_cancel("timeout-cancel")
            raise asyncio.TimeoutError()
        with patch.object(worker, "run_demo_task", side_effect=timeout_after_cancel):
            self.assertTrue(await worker.run_one())
        task = db.get_task("timeout-cancel")
        self.assertEqual(task["status"], "cancelled")
        self.assertEqual(task["attempts"], 1)
        self.assertEqual(db.claim_next_task(), None)

    async def test_exception_with_pending_cancellation_is_not_retried(self):
        db.create_task("error-cancel", "workspace_research", "Summarize these files", "offline-demo")
        async def fail_after_cancel(*args):
            db.request_cancel("error-cancel")
            raise RuntimeError("interrupted")
        with patch.object(worker, "run_demo_task", side_effect=fail_after_cancel):
            self.assertTrue(await worker.run_one())
        task = db.get_task("error-cancel")
        self.assertEqual(task["status"], "cancelled")
        self.assertEqual(task["attempts"], 1)

    async def test_workflow_failure_state_is_overridden_by_pending_cancellation(self):
        db.create_task("failed-cancel", "workspace_research", "Summarize these files", "offline-demo")
        async def fail_after_cancel(*args):
            db.request_cancel("failed-cancel")
            db.update_task("failed-cancel", status="failed", error="workflow failed")
            raise RuntimeError("workflow failed")
        with patch.object(worker, "run_demo_task", side_effect=fail_after_cancel):
            self.assertTrue(await worker.run_one())
        task = db.get_task("failed-cancel")
        self.assertEqual(task["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()

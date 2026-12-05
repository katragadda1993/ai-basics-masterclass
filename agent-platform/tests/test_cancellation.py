import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db


class CancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [patch.object(db, "DATA_DIR", root), patch.object(db, "DB_PATH", root / "cancel.sqlite3")]
        for item in self.patches:
            item.start()
        db.init_db()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_queued_task_cancels_immediately(self):
        db.create_task("queued-1", "workspace_research", "Summarize this workspace", "offline-demo")
        self.assertEqual(db.request_cancel("queued-1"), "cancelled")
        self.assertEqual(db.get_task("queued-1")["status"], "cancelled")
        self.assertIsNone(db.claim_next_task())

    def test_running_task_sets_cooperative_flag(self):
        db.create_task("running-1", "workspace_research", "Summarize this workspace", "offline-demo")
        db.claim_next_task()
        self.assertEqual(db.request_cancel("running-1"), "cancelling")
        self.assertTrue(db.cancellation_requested("running-1"))

    def test_unknown_task_returns_none(self):
        self.assertIsNone(db.request_cancel("missing"))


if __name__ == "__main__":
    unittest.main()

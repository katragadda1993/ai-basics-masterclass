import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db


class CheckpointClaimTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "queue.sqlite3"),
        ]
        for item in self.patches:
            item.start()
        db.init_db()
        db.create_task("claim-task", "workspace_research", "A sufficiently detailed request.", "offline-demo")

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_only_first_execution_claims_pending_step(self):
        first = db.start_step("claim-task", "collect", 1, '{"scope":"workspace"}')
        second = db.start_step("claim-task", "collect", 1, '{"scope":"workspace"}')
        self.assertTrue(first["claimed"])
        self.assertEqual(first["status"], "running")
        self.assertFalse(second["claimed"])
        self.assertIsNone(second["claim_token"])
        self.assertFalse(db.complete_step("claim-task", "collect", '{"forged":true}', "not-the-owner"))
        self.assertEqual(second["status"], "running")
        self.assertNotIn("claim_token", db.list_steps("claim-task")[0])

    def test_checkpoint_identity_cannot_change_on_retry(self):
        db.start_step("claim-task", "collect", 1, '{"scope":"workspace"}')
        with self.assertRaises(ValueError):
            db.start_step("claim-task", "collect", 1, '{"scope":"different"}')
        with self.assertRaises(ValueError):
            db.start_step("claim-task", "collect", 2, '{"scope":"workspace"}')

    def test_failed_step_can_be_reclaimed_but_completed_step_cannot(self):
        first = db.start_step("claim-task", "collect", 1, '{"scope":"workspace"}')
        self.assertTrue(db.fail_step("claim-task", "collect", "transient", first["claim_token"]))
        retry = db.start_step("claim-task", "collect", 1, '{"scope":"workspace"}')
        self.assertTrue(retry["claimed"])
        self.assertFalse(db.fail_step("claim-task", "collect", "stale failure", first["claim_token"]))
        self.assertTrue(db.complete_step("claim-task", "collect", '{"count":2}', retry["claim_token"]))
        completed = db.start_step("claim-task", "collect", 1, '{"scope":"workspace"}')
        self.assertFalse(completed["claimed"])
        self.assertEqual(completed["status"], "completed")


if __name__ == "__main__":
    unittest.main()

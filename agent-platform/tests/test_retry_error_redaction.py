import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db


class RetryErrorRedactionTests(unittest.TestCase):
    def test_retry_failure_never_persists_raw_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(db, "DATA_DIR", root), patch.object(db, "DB_PATH", root / "test.sqlite3"):
                db.init_db()
                db.create_task("redact-retry", "workspace_research", "A sufficiently long prompt", "test")
                db.update_task("redact-retry", status="running")
                secret = "RETRY_SECRET_SENTINEL"
                db.fail_or_retry("redact-retry", f"request https://internal.example/?token={secret}", max_attempts=1)
                record = db.get_task("redact-retry")
                visible = str(record)
                self.assertNotIn(secret, visible)
                self.assertNotIn("internal.example", visible)
                self.assertIn("Workflow attempt failed", visible)
                self.assertEqual(record["status"], "failed")

    def test_retry_scheduled_persists_only_generic_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(db, "DATA_DIR", root), patch.object(db, "DB_PATH", root / "test.sqlite3"):
                db.init_db()
                db.create_task("redact-retry-queued", "workspace_research", "A sufficiently long prompt", "test")
                db.update_task("redact-retry-queued", status="running")
                secret = "QUEUED_SECRET_SENTINEL"
                db.fail_or_retry("redact-retry-queued", f"request https://internal.example/?token={secret}", max_attempts=3)
                record = db.get_task("redact-retry-queued")
                visible = str(record)
                self.assertEqual(record["status"], "queued")
                self.assertIn("Workflow attempt failed", record["error"])
                self.assertNotIn(secret, visible)
                self.assertNotIn("internal.example", visible)


if __name__ == "__main__":
    unittest.main()

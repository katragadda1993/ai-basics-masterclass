import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import approvals, db


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [patch.object(db, "DATA_DIR", root), patch.object(db, "DB_PATH", root / "approvals.sqlite3")]
        for item in self.patches:
            item.start()
        db.init_db()
        approvals.init_approvals()
        db.create_task("task-a", "workspace_research", "Prepare a report", "local")

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def create(self):
        return approvals.create_approval("task-a", "message.send", "Send prepared message",
                                          {"recipient": "person@example.test", "body": "Hello"})

    def test_approval_binds_exact_payload_digest_and_does_not_execute(self):
        row = self.create()
        self.assertEqual(len(row["payload_sha256"]), 64)
        self.assertEqual(row["status"], "pending")
        decided = approvals.decide_approval("task-a", row["approval_id"], "approved")
        self.assertEqual(decided["status"], "approved")
        self.assertIn("was not executed", db.get_task("task-a")["events"][-1]["detail"])

    def test_rejection_is_terminal_and_idempotent(self):
        row = self.create()
        first = approvals.decide_approval("task-a", row["approval_id"], "rejected", note="Not authorized")
        second = approvals.decide_approval("task-a", row["approval_id"], "rejected", note="Not authorized")
        self.assertEqual(first["approval_id"], second["approval_id"])
        with self.assertRaises(FileExistsError):
            approvals.decide_approval("task-a", row["approval_id"], "approved")

    def test_credential_like_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            approvals.create_approval("task-a", "message.send", "Send", {"api_key": "never store"})

    def test_payload_is_canonical_and_bound(self):
        first = approvals.create_approval("task-a", "document.publish", "Publish", {"b": 2, "a": 1})
        second = approvals.create_approval("task-a", "document.publish", "Publish", {"a": 1, "b": 2})
        self.assertEqual(first["payload_sha256"], second["payload_sha256"])

    def test_oversized_serialized_payload_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exceeds 65536 bytes"):
            approvals.create_approval("task-a", "message.send", "Send", {"body": "x" * 65536})

    def test_nested_payload_size_is_bounded_after_serialization(self):
        payload = {"items": [{"value": "x" * 3000} for _ in range(30)]}
        with self.assertRaisesRegex(ValueError, "exceeds 65536 bytes"):
            approvals.create_approval("task-a", "message.send", "Send", payload)

    def test_non_finite_numbers_are_rejected(self):
        with self.assertRaises(ValueError):
            approvals.create_approval("task-a", "message.send", "Send", {"amount": float("nan")})

    def test_tampered_payload_is_rejected_on_inspection(self):
        row = self.create()
        with db.connect() as conn:
            conn.execute("UPDATE approvals SET payload_json=? WHERE approval_id=?",
                         ('{"recipient":"attacker@example.test","body":"Changed"}', row["approval_id"]))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            approvals.get_approval("task-a", row["approval_id"])

    def test_tampered_payload_cannot_be_approved(self):
        row = self.create()
        with db.connect() as conn:
            conn.execute("UPDATE approvals SET payload_json=? WHERE approval_id=?",
                         ('{"recipient":"attacker@example.test","body":"Changed"}', row["approval_id"]))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            approvals.decide_approval("task-a", row["approval_id"], "approved")
        with db.connect() as conn:
            status = conn.execute("SELECT status FROM approvals WHERE approval_id=?",
                                  (row["approval_id"],)).fetchone()["status"]
        self.assertEqual(status, "pending")

    def test_tampered_payload_is_rejected_in_task_approval_list(self):
        row = self.create()
        with db.connect() as conn:
            conn.execute("UPDATE approvals SET payload_json=? WHERE approval_id=?",
                         ('{"recipient":"attacker@example.test"}', row["approval_id"]))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            approvals.list_approvals("task-a")

    def test_per_task_approval_quota_is_enforced(self):
        for _ in range(approvals.MAX_APPROVALS_PER_TASK):
            self.create()
        with self.assertRaisesRegex(ValueError, "approval limit"):
            self.create()
        with db.connect() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM approvals WHERE task_id='task-a'"
            ).fetchone()[0]
        self.assertEqual(count, approvals.MAX_APPROVALS_PER_TASK)

    def test_unknown_task_and_invalid_ttl_are_rejected(self):
        with self.assertRaises(KeyError):
            approvals.create_approval("missing", "message.send", "Send", {})
        with self.assertRaises(ValueError):
            approvals.create_approval("task-a", "message.send", "Send", {}, ttl_seconds=5)


    def test_concurrent_approval_submissions_cannot_exceed_task_quota(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        for _ in range(approvals.MAX_APPROVALS_PER_TASK - 4):
            self.create()
        barrier = Barrier(8)

        def submit(index):
            barrier.wait()
            try:
                approvals.create_approval(
                    "task-a", "message.send", f"Concurrent request {index}",
                    {"body": f"message {index}"},
                )
                return "created"
            except ValueError as exc:
                if "approval limit" in str(exc):
                    return "limited"
                raise

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(submit, range(8)))
        self.assertEqual(outcomes.count("created"), 4)
        self.assertEqual(outcomes.count("limited"), 4)
        with db.connect() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM approvals WHERE task_id='task-a'"
            ).fetchone()[0]
        self.assertEqual(count, approvals.MAX_APPROVALS_PER_TASK)


    def test_database_connections_keep_wal_and_busy_timeout(self):
        # WAL is initialized once by init_db; ordinary connections only verify
        # the persistent mode and configure a bounded writer wait.
        with db.connect() as conn:
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
            self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 15000)
        with db.connect() as conn:
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
            self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 15000)


    def test_concurrent_conflicting_decisions_are_single_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        row = self.create()
        barrier = Barrier(2)

        def decide(value):
            barrier.wait()
            try:
                result = approvals.decide_approval(
                    "task-a", row["approval_id"], value, note=f"decision {value}"
                )
                return ("decided", result["status"])
            except FileExistsError:
                return ("conflict", value)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(decide, ("approved", "rejected")))

        self.assertEqual(sum(kind == "decided" for kind, _ in outcomes), 1)
        self.assertEqual(sum(kind == "conflict" for kind, _ in outcomes), 1)
        stored = approvals.get_approval("task-a", row["approval_id"])
        self.assertIn(stored["status"], {"approved", "rejected"})
        with db.connect() as conn:
            decisions = conn.execute(
                "SELECT COUNT(*) FROM events WHERE task_id='task-a' AND event_type='approval_decided'"
            ).fetchone()[0]
        self.assertEqual(decisions, 1)


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path
import app

class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.DB = Path(self.tmp.name) / "test.db"
    def tearDown(self):
        self.tmp.cleanup()
    def test_health(self):
        self.assertEqual(app.health()["status"], "ok")
    def test_idempotency(self):
        a = app.create_task(app.TaskIn(prompt="Prepare a launch plan", workflow="planning", idempotency_key="same"))
        b = app.create_task(app.TaskIn(prompt="Prepare a launch plan", workflow="planning", idempotency_key="same"))
        self.assertEqual(a["id"], b["id"])
    def test_demo_discloses_no_research(self):
        row = app.create_task(app.TaskIn(prompt="Research a topic", workflow="research"))
        self.assertIn("no external sources were queried", row["result"])
    def test_rejects_unavailable_workflow(self):
        with self.assertRaises(Exception):
            app.create_task(app.TaskIn(prompt="Do something", workflow="browser"))
    def test_history_contains_events(self):
        row = app.create_task(app.TaskIn(prompt="Plan a project", workflow="planning"))
        detail = app.get_task(row["id"])
        self.assertEqual(detail["task"]["status"], "completed")
        self.assertEqual([e["kind"] for e in detail["events"]], ["queued", "completed"])

if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db
from app import demo


class CheckpointRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "queue.sqlite3"),
            patch.object(demo, "DATA_DIR", root),
        ]
        for item in self.patches:
            item.start()
        db.init_db()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    async def test_demo_resumes_completed_report_checkpoint_after_recovery(self):
        task_id = "resume-demo-1"
        prompt = "Summarize the available documents and identify open questions."
        db.create_task(task_id, "workspace_research", prompt, "offline-demo")
        db.claim_next_task(3)

        report = "# Persisted report\n\nThis output must be reused."
        report_claim = db.start_step(task_id, "build_report", 1, json.dumps({"workflow": "workspace_research", "prompt": prompt}))
        db.complete_step(task_id, "build_report", json.dumps({"report": report}), report_claim["claim_token"])
        db.start_step(task_id, "write_artifact", 2, json.dumps({"task_id": task_id}))

        self.assertEqual(db.recover_interrupted_tasks(3), 1)
        steps = db.list_steps(task_id)
        self.assertEqual(steps[0]["status"], "completed")
        self.assertEqual(steps[1]["status"], "pending")

        await demo.run_demo_task(task_id, "workspace_research", prompt)

        task = db.get_task(task_id)
        self.assertEqual(task["status"], "completed")
        self.assertEqual(task["result"], report)
        self.assertEqual(Path(task["artifact_path"]).read_text(encoding="utf-8"), report + "\n")
        final_steps = db.list_steps(task_id)
        self.assertEqual([step["status"] for step in final_steps], ["completed", "completed"])
        self.assertTrue(any(event["event_type"] == "checkpoint_reused" for event in task["events"]))

    def test_completed_checkpoint_is_not_reopened(self):
        db.create_task("step-once", "workspace_research", "A sufficiently long request.", "offline-demo")
        claim = db.start_step("step-once", "first", 1)
        self.assertTrue(db.complete_step("step-once", "first", '{"ok":true}', claim["claim_token"]))
        step = db.start_step("step-once", "first", 1)
        self.assertEqual(step["status"], "completed")
        self.assertFalse(db.complete_step("step-once", "first", '{"ok":false}', claim["claim_token"]))
        self.assertEqual(json.loads(db.list_steps("step-once")[0]["output_json"]), {"ok": True})


if __name__ == "__main__":
    unittest.main()

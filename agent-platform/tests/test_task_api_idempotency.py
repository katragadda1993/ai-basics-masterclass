import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import db, main


class TaskSubmissionIdempotencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [
            patch.object(db, "DATA_DIR", root),
            patch.object(db, "DB_PATH", root / "test.sqlite3"),
            patch.object(main, "DATA_DIR", root),
            patch.object(main, "ensure_workspace"),
            patch.object(main, "run_demo_task", new_callable=AsyncMock),
        ]
        for item in self.patches:
            item.start()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_same_key_and_payload_reuses_task(self):
        headers = {"Idempotency-Key": "api-request-0001"}
        payload = {
            "workflow": "workspace_research",
            "prompt": "Summarize the files in this workspace",
            "demo": True,
        }
        first = self.client.post("/api/tasks", json=payload, headers=headers)
        second = self.client.post("/api/tasks", json=payload, headers=headers)
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertFalse(first.json()["reused"])
        self.assertTrue(second.json()["reused"])

    def test_same_key_with_changed_payload_conflicts(self):
        headers = {"Idempotency-Key": "api-request-0002"}
        first = self.client.post("/api/tasks", json={
            "workflow": "workspace_research",
            "prompt": "Summarize the files in this workspace",
            "demo": True,
        }, headers=headers)
        second = self.client.post("/api/tasks", json={
            "workflow": "document_draft",
            "prompt": "Draft a concise update using these notes",
            "demo": True,
        }, headers=headers)
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 409)

    def test_short_key_is_rejected(self):
        response = self.client.post("/api/tasks", json={
            "workflow": "workspace_research",
            "prompt": "Summarize the files in this workspace",
            "demo": True,
        }, headers={"Idempotency-Key": "short"})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()

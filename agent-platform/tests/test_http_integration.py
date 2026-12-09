"""HTTP integration tests for the local demo contract."""
import json
from concurrent.futures import ThreadPoolExecutor
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

APP = Path(__file__).parents[1] / "app.py"

class ServerCase(unittest.TestCase):
    def start_server(self, demo):
        self.tmp = tempfile.TemporaryDirectory()
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        env = os.environ.copy()
        env.update({"AGENT_DATA_DIR": self.tmp.name, "HOST": "127.0.0.1",
                    "PORT": str(self.port), "DEMO_MODE": str(demo).lower()})
        self.proc = subprocess.Popen([sys.executable, str(APP)], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.base = f"http://127.0.0.1:{self.port}"
        for _ in range(60):
            try:
                urllib.request.urlopen(self.base + "/api/health", timeout=.2)
                return
            except Exception:
                if self.proc.poll() is not None:
                    self.fail("server exited during startup")
                time.sleep(.1)
        self.fail("server did not become healthy")

    def tearDown(self):
        if hasattr(self, "proc"):
            self.proc.terminate()
            try: self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if hasattr(self, "tmp"):
            self.tmp.cleanup()

    def request(self, path, payload=None, extra_headers=None):
        data = None if payload is None else json.dumps(payload).encode()
        headers = {"Content-Type": "application/json"} if data else {}
        headers.update(extra_headers or {})
        req = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            response = urllib.request.urlopen(req, timeout=3)
            return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_demo_task_persists_result_and_ordered_trace(self):
        self.start_server(True)
        status, created = self.request("/api/tasks", {"workflow":"research","prompt":"Compare options"})
        self.assertEqual(status, 201)
        status, detail = self.request("/api/tasks/" + created["id"])
        self.assertEqual(status, 200)
        self.assertEqual(detail["task"]["status"], "completed")
        self.assertEqual(detail["task"]["result"]["workflow"], "research")
        self.assertEqual([e["kind"] for e in detail["events"]],
                         ["accepted", "queued", "planning", "execution", "completed"])

    def test_duplicate_submission_with_same_idempotency_key_creates_one_task(self):
        self.start_server(True)
        headers = {"Idempotency-Key": "planning-run-0001"}
        payload = {"workflow": "planning", "prompt": "Prepare a weekly plan"}
        first_status, first = self.request("/api/tasks", payload, headers)
        second_status, second = self.request("/api/tasks", payload, headers)
        self.assertEqual(first_status, 201)
        self.assertEqual(second_status, 200)
        self.assertEqual(first["id"], second["id"])
        self.assertTrue(second["idempotent_replay"])
        status, listing = self.request("/api/tasks")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["tasks"]), 1)

    def test_concurrent_duplicate_submissions_create_exactly_one_task(self):
        self.start_server(True)
        headers = {"Idempotency-Key": "concurrent-request-0001"}
        payload = {"workflow": "research", "prompt": "Compare scheduling methods"}
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(
                lambda _: self.request("/api/tasks", payload, headers), range(8)))
        statuses = sorted(status for status, _ in responses)
        self.assertEqual(statuses, [200] * 7 + [201])
        ids = {body["id"] for _, body in responses}
        self.assertEqual(len(ids), 1)
        status, listing = self.request("/api/tasks")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["tasks"]), 1)

    def test_same_idempotency_key_with_changed_payload_returns_conflict(self):
        self.start_server(True)
        headers = {"Idempotency-Key": "stable-task-key-0001"}
        first_status, first = self.request("/api/tasks",
            {"workflow": "planning", "prompt": "Prepare a weekly plan"}, headers)
        conflict_status, conflict = self.request("/api/tasks",
            {"workflow": "research", "prompt": "Research a different topic"}, headers)
        self.assertEqual(first_status, 201)
        self.assertEqual(conflict_status, 409)
        self.assertEqual(conflict["error"], "idempotency_key_reused")
        self.assertEqual(conflict["id"], first["id"])
        status, listing = self.request("/api/tasks")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["tasks"]), 1)

    def test_invalid_idempotency_key_is_rejected(self):
        self.start_server(True)
        status, body = self.request("/api/tasks", {"workflow": "research", "prompt": "x"},
                                    {"Idempotency-Key": "bad"})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "invalid_idempotency_key")

    def test_non_object_json_is_rejected_without_server_error(self):
        self.start_server(True)
        status, body = self.request("/api/tasks", ["not", "an", "object"])
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "json_object_required")

    def test_live_mode_fails_closed_instead_of_creating_stuck_tasks(self):
        self.start_server(False)
        status, body = self.request("/api/tasks", {"workflow":"research","prompt":"Do real work"})
        self.assertEqual(status, 503)
        self.assertEqual(body["error"], "live_execution_not_configured")
        status, listing = self.request("/api/tasks")
        self.assertEqual(status, 200)
        self.assertEqual(listing["tasks"], [])

if __name__ == "__main__":
    unittest.main()

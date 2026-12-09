"""HTTP integration tests for the local demo contract."""
import json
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

    def request(self, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.base + path, data=data,
            headers={"Content-Type": "application/json"} if data else {})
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

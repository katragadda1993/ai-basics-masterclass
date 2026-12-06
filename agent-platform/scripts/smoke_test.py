#!/usr/bin/env python3
"""Manual end-to-end smoke test for a running local platform instance.

Uses only the Python standard library. It submits an offline-demo task, waits for
terminal state, checks persisted steps/events, and downloads the generated report.
It never calls a cloud model or performs external side effects.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = os.environ.get("PLATFORM_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = int(os.environ.get("SMOKE_TIMEOUT_SECONDS", "45"))


def request(path: str, method: str = "GET", payload: dict | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            body = response.read()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path}: HTTP {exc.code}: {detail}") from exc


def main() -> int:
    status, health = request("/api/health")
    assert status == 200 and health.get("status") in {"ok", "degraded"}, health
    print(f"[ok] health endpoint: {health.get('status')} ({health.get('mode')})")

    _, created = request("/api/tasks", "POST", {
        "workflow": "workspace_research",
        "prompt": "Inspect the workspace and summarize the available evidence.",
        "demo": True,
    })
    task_id = created["id"]
    print(f"[ok] submitted offline task: {task_id}")

    deadline = time.monotonic() + TIMEOUT
    task = None
    while time.monotonic() < deadline:
        _, task = request(f"/api/tasks/{task_id}")
        if task["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError(f"task did not finish within {TIMEOUT}s; last state={task}")

    if task["status"] != "completed":
        raise RuntimeError(f"task ended as {task['status']}: {task.get('error')}")
    assert task.get("result"), "completed task has no result"
    print("[ok] task reached completed state with a result")

    _, steps = request(f"/api/tasks/{task_id}/steps")
    step_names = {step["step_key"] for step in steps["steps"]}
    assert {"build_report", "write_artifact"}.issubset(step_names), step_names
    assert all(step["status"] == "completed" for step in steps["steps"]), steps
    print(f"[ok] persisted checkpoints: {', '.join(sorted(step_names))}")

    _, events = request(f"/api/tasks/{task_id}")
    event_types = {event["event_type"] for event in events["events"]}
    assert "completed" in event_types, event_types
    print("[ok] completion event persisted")

    artifact_req = urllib.request.Request(BASE + f"/api/tasks/{task_id}/artifact")
    with urllib.request.urlopen(artifact_req, timeout=10) as response:
        report = response.read().decode("utf-8")
        assert response.status == 200 and len(report.strip()) > 20
    output = Path(os.environ.get("SMOKE_OUTPUT", f"smoke-report-{task_id}.md"))
    output.write_text(report, encoding="utf-8")
    print(f"[ok] report download verified: {output}")
    print("SMOKE TEST PASSED (offline demo path; no model inference tested)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"SMOKE TEST FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)

"""SQLite-backed worker loop with restart recovery and bounded retries."""
import asyncio
import os
from . import db
from .demo import run_demo_task
from .workflows import run_task

POLL_SECONDS = max(0.25, float(os.getenv("WORKER_POLL_SECONDS", "1")))
MAX_ATTEMPTS = max(1, min(int(os.getenv("WORKER_MAX_ATTEMPTS", "3")), 5))
TASK_TIMEOUT_SECONDS = max(10, int(os.getenv("TASK_TIMEOUT_SECONDS", "900")))


def _cancel_if_requested(task_id: str) -> bool:
    """Finalize a cooperative cancellation before applying retry policy."""
    if not db.cancellation_requested(task_id):
        return False
    current = db.get_task(task_id)
    if current and current["status"] not in {"completed", "failed", "cancelled"}:
        db.update_task(task_id, status="cancelled", error="Task cancelled by user")
        db.add_event(task_id, "cancelled", "Worker finalized pending cancellation")
    return True


async def run_one() -> bool:
    task = db.claim_next_task(MAX_ATTEMPTS)
    if not task:
        return False
    task_id = task["id"]
    try:
        if _cancel_if_requested(task_id):
            return True
        if task["model"] == "offline-demo":
            await asyncio.wait_for(run_demo_task(task_id, task["workflow"], task["prompt"]), timeout=TASK_TIMEOUT_SECONDS)
        else:
            await asyncio.wait_for(run_task(task_id, task["workflow"], task["prompt"], task["model"]), timeout=TASK_TIMEOUT_SECONDS)
        latest = db.get_task(task_id)
        if latest and latest["status"] == "failed":
            if not _cancel_if_requested(task_id):
                db.fail_or_retry(task_id, latest.get("error") or "Workflow failed", MAX_ATTEMPTS)
    except asyncio.TimeoutError:
        if not _cancel_if_requested(task_id):
            db.fail_or_retry(task_id, f"Task exceeded {TASK_TIMEOUT_SECONDS}s timeout", MAX_ATTEMPTS)
    except Exception as exc:
        if not _cancel_if_requested(task_id):
            db.fail_or_retry(task_id, str(exc), MAX_ATTEMPTS)
    return True


async def worker_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        worked = await run_one()
        if not worked:
            try:
                await asyncio.wait_for(stop.wait(), timeout=POLL_SECONDS)
            except asyncio.TimeoutError:
                pass

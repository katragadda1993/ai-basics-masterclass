"""SQLite-backed worker loop with restart recovery and bounded retries."""
import asyncio
import os
from . import db
from .demo import run_demo_task
from .provider import OpenAICompatibleLocalProvider
from .workflows import run_task

POLL_SECONDS = max(0.25, float(os.getenv("WORKER_POLL_SECONDS", "1")))
MAX_ATTEMPTS = max(1, min(int(os.getenv("WORKER_MAX_ATTEMPTS", "3")), 5))
TASK_TIMEOUT_SECONDS = max(10, int(os.getenv("TASK_TIMEOUT_SECONDS", "900")))

async def run_one() -> bool:
    task = db.claim_next_task(MAX_ATTEMPTS)
    if not task:
        return False
    try:
        if db.cancellation_requested(task["id"]):
            db.update_task(task["id"], status="cancelled", error="Task cancelled before execution")
            db.add_event(task["id"], "cancelled", "Cancelled before worker execution")
            return True
        if task["model"] == "offline-demo":
            await asyncio.wait_for(run_demo_task(task["id"], task["workflow"], task["prompt"]), timeout=TASK_TIMEOUT_SECONDS)
        else:
            await asyncio.wait_for(run_task(task["id"], task["workflow"], task["prompt"], task["model"]), timeout=TASK_TIMEOUT_SECONDS)
        latest = db.get_task(task["id"])
        if latest and latest["status"] == "failed":
            db.fail_or_retry(task["id"], latest.get("error") or "Workflow failed", MAX_ATTEMPTS)
    except asyncio.TimeoutError:
        db.fail_or_retry(task["id"], f"Task exceeded {TASK_TIMEOUT_SECONDS}s timeout", MAX_ATTEMPTS)
    except Exception as exc:
        db.fail_or_retry(task["id"], str(exc), MAX_ATTEMPTS)
    return True

async def worker_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        worked = await run_one()
        if not worked:
            try:
                await asyncio.wait_for(stop.wait(), timeout=POLL_SECONDS)
            except asyncio.TimeoutError:
                pass

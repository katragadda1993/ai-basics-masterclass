"""Task persistence and execution behavior tests."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from agent_platform.core.tasks import execute_prompt
from agent_platform.models.ollama import ProviderError
from agent_platform.storage.sqlite import TaskStore


class FakeProvider:
    async def chat(self, model: str, prompt: str) -> str:
        return f"local:{model}:{prompt}"


class FailingProvider:
    async def chat(self, model: str, prompt: str) -> str:
        raise ProviderError("provider offline")


def test_task_success_is_persisted(tmp_path: Path) -> None:
    store = TaskStore(str(tmp_path / "tasks.db"))
    task = asyncio.run(execute_prompt(store, FakeProvider(), "hello", "test-model"))

    assert task["status"] == "succeeded"
    assert task["response"] == "local:test-model:hello"
    assert store.get(str(task["id"])) == task


def test_task_failure_is_persisted(tmp_path: Path) -> None:
    store = TaskStore(str(tmp_path / "tasks.db"))
    task = asyncio.run(execute_prompt(store, FailingProvider(), "hello", "test-model"))

    assert task["status"] == "failed"
    assert task["error"] == "provider offline"
    assert len(store.list()) == 1


def test_task_prompt_validation() -> None:
    from agent_platform.api.app import app

    client = TestClient(app)
    response = client.post("/v1/tasks", json={"prompt": "", "model": "test"})
    assert response.status_code == 422


def test_unknown_task_returns_404() -> None:
    from agent_platform.api.app import app

    client = TestClient(app)
    response = client.get("/v1/tasks/not-a-real-id")
    assert response.status_code == 404

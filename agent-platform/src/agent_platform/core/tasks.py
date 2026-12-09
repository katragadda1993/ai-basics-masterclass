"""Task orchestration for the initial single-model execution path."""

from typing import Protocol

from agent_platform.models.ollama import ProviderError
from agent_platform.storage.sqlite import TaskStore


class ChatProvider(Protocol):
    """Minimal provider contract used by the orchestration layer."""

    async def chat(self, model: str, prompt: str) -> str: ...


async def execute_prompt(
    store: TaskStore, provider: ChatProvider, prompt: str, model: str
) -> dict[str, object]:
    """Persist first, then execute; failures remain visible in task history."""

    task = store.create(prompt, model)
    task_id = str(task["id"])
    try:
        result = await provider.chat(model, prompt)
        store.finish(task_id, result)
    except ProviderError as exc:
        store.fail(task_id, str(exc))
    except Exception as exc:
        # Do not strand a task in "running" if an unexpected adapter failure occurs.
        store.fail(task_id, f"Unexpected provider failure: {type(exc).__name__}")
    refreshed = store.get(task_id)
    assert refreshed is not None
    return refreshed

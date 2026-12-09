"""Task orchestration for the initial single-model execution path."""

from agent_platform.models.ollama import OllamaProvider, ProviderError
from agent_platform.storage.sqlite import TaskStore


async def execute_prompt(
    store: TaskStore, provider: OllamaProvider, prompt: str, model: str
) -> dict[str, object]:
    """Persist first, then execute; failures remain visible in task history."""

    task = store.create(prompt, model)
    task_id = str(task["id"])
    try:
        result = await provider.chat(model, prompt)
        store.finish(task_id, result)
    except ProviderError as exc:
        store.fail(task_id, str(exc))
    refreshed = store.get(task_id)
    assert refreshed is not None
    return refreshed

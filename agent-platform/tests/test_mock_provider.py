from __future__ import annotations

import pytest

from agent_platform.mock_provider import MockChatCompletionProvider
from agent_platform.provider_contracts import ProviderProtocolError


def response(calls=(), content=None, finish="stop"):
    return {"choices": [{"message": {
        "role": "assistant",
        "content": content,
        "tool_calls": list(calls),
    }, "finish_reason": "tool_calls" if calls else finish}]}


def call(call_id, name, arguments):
    import json
    return {"id": call_id, "type": "function", "function": {
        "name": name, "arguments": json.dumps(arguments),
    }}


@pytest.mark.asyncio
async def test_mock_provider_continues_after_tool_results_by_exact_call_id():
    seen = []

    async def execute(name, arguments):
        seen.append((name, dict(arguments)))
        return {"content": f"result:{arguments['key']}"}

    provider = MockChatCompletionProvider([
        response([call("c-1", "lookup", {"key": "a"}),
                  call("c-2", "lookup", {"key": "b"})]),
        response(content="completed"),
    ])
    result = await provider.run(execute)

    assert seen == [("lookup", {"key": "a"}), ("lookup", {"key": "b"})]
    assert result.content == "completed"
    assert result.tool_calls_executed == 2
    assert result.rounds == 2
    tool_messages = [item for item in result.transcript if item["role"] == "tool"]
    assert [(item["tool_call_id"], item["content"]) for item in tool_messages] == [
        ("c-1", "result:a"), ("c-2", "result:b")
    ]


@pytest.mark.asyncio
async def test_mock_provider_fails_closed_before_over_budget_dispatch():
    calls = 0

    async def execute(name, arguments):
        nonlocal calls
        calls += 1
        return {"content": "ok"}

    provider = MockChatCompletionProvider(
        [response([call("c-1", "write", {}), call("c-2", "write", {})])],
        max_tool_calls=1,
    )
    with pytest.raises(ProviderProtocolError, match="tool-call limit"):
        await provider.run(execute)
    assert calls == 0


@pytest.mark.asyncio
async def test_mock_provider_rejects_replayed_call_ids():
    async def execute(name, arguments):
        return {"content": "ok"}

    provider = MockChatCompletionProvider([
        response([call("same", "read", {})]),
        response([call("same", "read", {})]),
    ])
    with pytest.raises(ProviderProtocolError, match="replayed"):
        await provider.run(execute)


@pytest.mark.asyncio
async def test_mock_provider_does_not_continue_after_script_exhaustion():
    async def execute(name, arguments):
        return {"content": "ok"}

    provider = MockChatCompletionProvider([response([call("c-1", "read", {})])])
    with pytest.raises(ProviderProtocolError, match="script ended"):
        await provider.run(execute)


@pytest.mark.asyncio
async def test_mock_provider_requires_executor_result_object():
    async def execute(name, arguments):
        return "not-an-object"

    provider = MockChatCompletionProvider([response([call("c-1", "read", {})])])
    with pytest.raises(ProviderProtocolError, match="result must be an object"):
        await provider.run(execute)


@pytest.mark.asyncio
async def test_mock_provider_bounds_tool_executor_timeout():
    import asyncio

    async def execute(name, arguments):
        await asyncio.sleep(0.05)
        return {"content": "too late"}

    provider = MockChatCompletionProvider(
        [response([call("c-timeout", "read", {})])],
        tool_timeout_seconds=0.001,
    )
    with pytest.raises(ProviderProtocolError, match="timed out"):
        await provider.run(execute)


@pytest.mark.asyncio
async def test_mock_provider_propagates_caller_cancellation():
    import asyncio

    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def execute(name, arguments):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    provider = MockChatCompletionProvider(
        [response([call("c-cancel", "read", {})])],
        tool_timeout_seconds=10,
    )
    task = asyncio.create_task(provider.run(execute))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cancelled.is_set()


def test_mock_provider_rejects_invalid_tool_timeout():
    for value in (0, -1, 301, True, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="tool_timeout_seconds"):
            MockChatCompletionProvider([response()], tool_timeout_seconds=value)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_rounds": 0},
        {"max_rounds": 65},
        {"max_rounds": True},
        {"max_rounds": 1.5},
        {"max_rounds": "8"},
        {"max_tool_calls": 0},
        {"max_tool_calls": 257},
        {"max_tool_calls": False},
        {"max_tool_calls": 1.5},
        {"max_tool_calls": "32"},
    ],
)
def test_mock_provider_rejects_invalid_loop_budgets(kwargs):
    with pytest.raises(ValueError):
        MockChatCompletionProvider([response()], **kwargs)

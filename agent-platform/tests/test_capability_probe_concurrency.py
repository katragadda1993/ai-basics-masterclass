from __future__ import annotations

import asyncio

import pytest

from agent_platform.capability_probe import CapabilityProbeRunner
from agent_platform.provider_capabilities import Support


@pytest.mark.asyncio
async def test_probe_runner_enforces_concurrency_limit_and_stable_order():
    active = 0
    peak = 0
    completed: list[str] = []

    def make_probe(name: str):
        async def probe() -> bool:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(0.01)
                completed.append(name)
                return True
            finally:
                active -= 1

        return probe

    runner = CapabilityProbeRunner(timeout_seconds=1, max_concurrency=2)
    result = await runner.run(
        provider_id="test-provider",
        model_id="exact-model-id",
        api_protocol="mock",
        probes={
            "streaming": make_probe("streaming"),
            "tool_calling": make_probe("tool_calling"),
            "structured_outputs": make_probe("structured_outputs"),
            "parallel_tool_calls": make_probe("parallel_tool_calls"),
        },
    )

    assert peak == 2
    assert sorted(completed) == sorted([
        "streaming", "tool_calling", "structured_outputs", "parallel_tool_calls"
    ])
    assert [item.feature for item in result.observations] == [
        "parallel_tool_calls", "streaming", "structured_outputs", "tool_calling"
    ]
    assert all(item.support is Support.SUPPORTED for item in result.observations)


@pytest.mark.asyncio
async def test_probe_runner_cancellation_does_not_leave_probe_tasks_running():
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def waiting_probe() -> bool:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    task = asyncio.create_task(
        CapabilityProbeRunner(timeout_seconds=30, max_concurrency=1).run(
            provider_id="p",
            model_id="m",
            api_protocol="mock",
            probes={"tool_calling": waiting_probe},
        )
    )
    await started.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert cancelled.is_set()

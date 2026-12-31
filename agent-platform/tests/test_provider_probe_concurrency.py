import asyncio

import pytest

from agent_platform.provider_capabilities import Support
from agent_platform.provider_probe import CapabilityProbeRunner


@pytest.mark.asyncio
async def test_probes_run_concurrently_but_respect_concurrency_limit():
    active = 0
    peak = 0

    async def probe():
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.03)
        active -= 1
        return True

    names = [
        "tool_calling", "parallel_tool_calls", "streaming",
        "cancellation", "token_accounting", "structured_outputs",
    ]
    runner = CapabilityProbeRunner(max_concurrency=2, total_timeout_seconds=1)
    profile, failures = await runner.run(
        provider_id="mock", model_id="contract", api_protocol="chat",
        probes={name: probe for name in names},
    )

    assert failures == {}
    assert peak == 2
    assert all(profile.features[name] is Support.SUPPORTED for name in names)


@pytest.mark.asyncio
async def test_total_deadline_cancels_queued_and_running_probes():
    started = 0
    cancelled = 0

    async def slow():
        nonlocal started, cancelled
        started += 1
        try:
            await asyncio.sleep(1)
        except asyncio.CancelledError:
            cancelled += 1
            raise
        return True

    runner = CapabilityProbeRunner(
        timeout_seconds=10, total_timeout_seconds=0.03, max_concurrency=1
    )
    profile, failures = await runner.run(
        provider_id="mock", model_id="deadline", api_protocol="chat",
        probes={
            "tool_calling": slow,
            "streaming": slow,
            "cancellation": slow,
        },
    )

    assert started == 1
    assert cancelled == 1
    assert len(failures) == 3
    assert list(failures.values()).count("timeout") == 1
    assert list(failures.values()).count("budget_exhausted") == 2
    assert profile.features["tool_calling"] is Support.UNKNOWN


@pytest.mark.parametrize("limit", [0, -1, 1.5, True, 17])
def test_concurrency_limit_rejects_invalid_values(limit):
    with pytest.raises(ValueError):
        CapabilityProbeRunner(max_concurrency=limit)

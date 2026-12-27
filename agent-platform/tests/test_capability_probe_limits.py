from __future__ import annotations

import asyncio

import pytest

from agent_platform.capability_probe import CapabilityProbeRunner
from agent_platform.provider_capabilities import Support


@pytest.mark.asyncio
async def test_probe_runner_never_exceeds_configured_concurrency():
    active = 0
    peak = 0
    lock = asyncio.Lock()

    async def probe():
        nonlocal active, peak
        async with lock:
            active += 1
            peak = max(peak, active)
        await asyncio.sleep(0.01)
        async with lock:
            active -= 1
        return True

    names = (
        "chat_completions",
        "responses_api",
        "tool_calling",
        "parallel_tool_calls",
        "structured_outputs",
        "streaming",
    )
    result = await CapabilityProbeRunner(
        timeout_seconds=1, max_concurrency=2
    ).run(
        provider_id="mock",
        model_id="contract-model",
        api_protocol="chat-completions",
        probes={name: probe for name in names},
    )

    assert peak == 2
    assert [item.feature for item in result.observations] == sorted(names)
    assert all(item.support is Support.SUPPORTED for item in result.observations)


@pytest.mark.asyncio
async def test_probe_failure_records_type_but_never_exception_message():
    async def unsafe_failure():
        raise RuntimeError("Bearer top-secret-token")

    result = await CapabilityProbeRunner().run(
        provider_id="mock",
        model_id="contract-model",
        api_protocol="chat-completions",
        probes={"tool_calling": unsafe_failure},
    )

    observation = result.observations[0]
    assert observation.support is Support.UNKNOWN
    assert observation.failure_kind == "RuntimeError"
    assert "top-secret-token" not in repr(result)
    assert "Bearer" not in repr(result)

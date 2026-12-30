import asyncio

import pytest

from agent_platform.provider_capabilities import Support
from agent_platform.provider_probe import CapabilityProbeRunner


@pytest.mark.asyncio
async def test_probe_runner_records_explicit_support_and_unknowns():
    async def yes():
        return True

    async def no():
        return False

    profile, failures = await CapabilityProbeRunner().run(
        provider_id="local", model_id="m1", api_protocol="chat-completions",
        probes={"tool_calling": yes, "parallel_tool_calls": no},
    )
    assert profile.features["tool_calling"] is Support.SUPPORTED
    assert profile.features["parallel_tool_calls"] is Support.UNSUPPORTED
    assert profile.features["streaming"] is Support.UNKNOWN
    assert failures == {}


@pytest.mark.asyncio
async def test_timeout_and_exception_remain_unknown_not_unsupported():
    async def slow():
        await asyncio.sleep(0.05)
        return True

    async def broken():
        raise RuntimeError("sensitive endpoint detail")

    profile, failures = await CapabilityProbeRunner(timeout_seconds=0.01).run(
        provider_id="gateway", model_id="m2", api_protocol="chat",
        probes={"streaming": slow, "tool_calling": broken},
    )
    assert profile.features["streaming"] is Support.UNKNOWN
    assert profile.features["tool_calling"] is Support.UNKNOWN
    assert failures == {"streaming": "timeout", "tool_calling": "probe_error"}
    assert "sensitive" not in str(failures)


@pytest.mark.asyncio
async def test_non_boolean_probe_result_is_not_coerced():
    async def ambiguous():
        return "yes"

    profile, failures = await CapabilityProbeRunner().run(
        provider_id="p", model_id="m", api_protocol="chat",
        probes={"tool_calling": ambiguous},
    )
    assert profile.features["tool_calling"] is Support.UNKNOWN
    assert failures == {"tool_calling": "invalid_probe_result"}


@pytest.mark.asyncio
async def test_caller_cancellation_propagates():
    started = asyncio.Event()

    async def blocked():
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(CapabilityProbeRunner(timeout_seconds=30).run(
        provider_id="p", model_id="m", api_protocol="chat",
        probes={"streaming": blocked},
    ))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_invalid_probe_configuration_rejected():
    runner = CapabilityProbeRunner()
    with pytest.raises(ValueError):
        await runner.run(
            provider_id="p", model_id="m", api_protocol="chat",
            probes={"unknown_feature": lambda: asyncio.sleep(0, result=True)},
        )


@pytest.mark.parametrize("timeout", [0, -1, True, 61])
def test_probe_deadline_is_bounded(timeout):
    with pytest.raises(ValueError):
        CapabilityProbeRunner(timeout_seconds=timeout)


@pytest.mark.asyncio
async def test_invalid_metadata_is_rejected_before_any_probe_runs():
    calls = 0

    async def should_not_run():
        nonlocal calls
        calls += 1
        return True

    with pytest.raises(ValueError):
        await CapabilityProbeRunner().run(
            provider_id="p", model_id="m", api_protocol="chat",
            context_limit=100, output_limit=101,
            probes={"tool_calling": should_not_run},
        )
    assert calls == 0


@pytest.mark.asyncio
async def test_unknown_feature_is_rejected_before_any_probe_runs():
    calls = 0

    async def should_not_run():
        nonlocal calls
        calls += 1
        return True

    with pytest.raises(ValueError):
        await CapabilityProbeRunner().run(
            provider_id="p", model_id="m", api_protocol="chat",
            probes={"tool_calling": should_not_run, "future_feature": should_not_run},
        )
    assert calls == 0



@pytest.mark.asyncio
async def test_total_probe_budget_bounds_cumulative_latency():
    calls = []

    async def first():
        calls.append("first")
        await asyncio.sleep(0.04)
        return True

    async def second():
        calls.append("second")
        await asyncio.sleep(0.04)
        return True

    profile, failures = await CapabilityProbeRunner(
        timeout_seconds=1, total_timeout_seconds=0.06
    ).run(
        provider_id="p", model_id="m", api_protocol="chat",
        probes={"tool_calling": first, "streaming": second},
    )
    assert calls == ["first", "second"]
    assert profile.features["tool_calling"] is Support.SUPPORTED
    assert profile.features["streaming"] is Support.UNKNOWN
    assert failures == {"streaming": "timeout"}


@pytest.mark.parametrize("total_timeout", [0, -1, True, 301])
def test_total_probe_budget_is_bounded(total_timeout):
    with pytest.raises(ValueError):
        CapabilityProbeRunner(total_timeout_seconds=total_timeout)

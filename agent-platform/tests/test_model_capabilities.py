import asyncio
import math

import pytest

from agent_platform.model_capabilities import (
    Capability, CapabilityEvidence, ModelCapabilityProfile, Support, probe_capabilities,
)


def test_profile_is_model_specific_and_unknown_is_not_supported():
    profile = ModelCapabilityProfile(
        "local-gateway", "model-exact-id", "chat-completions", 8192, 1024,
        {Capability.TOOL_CALLING: CapabilityEvidence(Support.UNKNOWN, "not_probed")},
    )
    assert not profile.supports(Capability.TOOL_CALLING)
    assert profile.to_dict()["model_id"] == "model-exact-id"
    assert profile.to_dict()["capabilities"]["tool_calling"]["support"] == "unknown"


def test_profile_rejects_invalid_limits_and_versions():
    with pytest.raises(ValueError):
        ModelCapabilityProfile("p", "m", "protocol", 0, None, {})
    with pytest.raises(ValueError):
        ModelCapabilityProfile("p", "m", "protocol", 100, None, {}, profile_version=2)


@pytest.mark.asyncio
async def test_probe_reports_supported_unsupported_and_unknown_without_leaking_errors():
    async def yes():
        return True

    async def no():
        return False

    async def broken():
        raise OSError("Bearer must-not-appear-in-profile")

    result = await probe_capabilities({
        Capability.TOOL_CALLING: yes,
        Capability.PARALLEL_TOOL_CALLS: no,
        Capability.STREAMING: broken,
    })
    assert result[Capability.TOOL_CALLING].support is Support.SUPPORTED
    assert result[Capability.PARALLEL_TOOL_CALLS].support is Support.UNSUPPORTED
    assert result[Capability.STREAMING].support is Support.UNKNOWN
    assert "Bearer" not in result[Capability.STREAMING].detail


@pytest.mark.asyncio
async def test_probe_timeout_is_unknown_and_cancellation_propagates():
    async def hangs():
        await asyncio.sleep(1)
        return True

    result = await probe_capabilities({Capability.CANCELLATION: hangs}, timeout_seconds=0.001)
    assert result[Capability.CANCELLATION].support is Support.UNKNOWN

    async def cancelled_probe():
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await probe_capabilities({Capability.CANCELLATION: cancelled_probe})


@pytest.mark.asyncio
async def test_probe_rejects_non_boolean_results_and_invalid_timeout():
    async def invalid():
        return "yes"

    with pytest.raises(ValueError):
        await probe_capabilities({}, timeout_seconds=0)
    result = await probe_capabilities({Capability.STRUCTURED_OUTPUTS: invalid})
    assert result[Capability.STRUCTURED_OUTPUTS].support is Support.UNKNOWN


@pytest.mark.asyncio
@pytest.mark.parametrize("timeout", [math.nan, math.inf, -math.inf, True])
async def test_probe_rejects_non_finite_or_boolean_timeouts(timeout):
    with pytest.raises(ValueError):
        await probe_capabilities({}, timeout_seconds=timeout)


@pytest.mark.asyncio
async def test_unexpected_probe_exception_is_isolated_and_redacted():
    async def broken():
        raise RuntimeError("secret=do-not-record")

    async def healthy():
        return True

    result = await probe_capabilities({
        Capability.TOOL_CALLING: broken,
        Capability.STREAMING: healthy,
    })
    assert result[Capability.TOOL_CALLING].support is Support.UNKNOWN
    assert result[Capability.TOOL_CALLING].detail == "probe failed"
    assert result[Capability.STREAMING].support is Support.SUPPORTED
    assert "do-not-record" not in str(result)

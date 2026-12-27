from __future__ import annotations

import asyncio

import pytest

from agent_platform.capability_probe import CapabilityProbeRunner
from agent_platform.provider_capabilities import Support


@pytest.mark.asyncio
async def test_probe_runner_records_supported_unsupported_and_unknown_without_leaking():
    async def supported():
        return True

    async def unsupported():
        return False

    async def broken():
        raise RuntimeError("Authorization: Bearer do-not-leak")

    result = await CapabilityProbeRunner(timeout_seconds=0.05).run(
        provider_id="local",
        model_id="exact-model",
        api_protocol="chat-completions",
        probes={
            "tool_calling": supported,
            "parallel_tool_calls": unsupported,
            "streaming": broken,
        },
        context_limit=8192,
    )

    assert result.profile.features["tool_calling"] is Support.SUPPORTED
    assert result.profile.features["parallel_tool_calls"] is Support.UNSUPPORTED
    assert result.profile.features["streaming"] is Support.UNKNOWN
    assert next(x for x in result.observations if x.feature == "streaming").failure_kind == "RuntimeError"
    assert "do-not-leak" not in repr(result)


@pytest.mark.asyncio
async def test_probe_timeout_remains_unknown_and_does_not_block_other_probes():
    async def slow():
        await asyncio.sleep(0.2)
        return True

    async def fast():
        return True

    result = await CapabilityProbeRunner(timeout_seconds=0.01, max_concurrency=2).run(
        provider_id="gateway",
        model_id="m",
        api_protocol="chat",
        probes={"streaming": slow, "tool_calling": fast},
    )
    assert result.profile.features["streaming"] is Support.UNKNOWN
    assert result.profile.features["tool_calling"] is Support.SUPPORTED
    assert next(x for x in result.observations if x.feature == "streaming").failure_kind == "timeout"


@pytest.mark.asyncio
async def test_probe_cancellation_propagates():
    started = asyncio.Event()

    async def wait_forever():
        started.set()
        await asyncio.sleep(60)
        return True

    task = asyncio.create_task(CapabilityProbeRunner().run(
        provider_id="p", model_id="m", api_protocol="chat",
        probes={"tool_calling": wait_forever},
    ))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_invalid_probe_return_is_unknown_not_truthy():
    async def ambiguous():
        return "yes"  # type: ignore[return-value]

    result = await CapabilityProbeRunner().run(
        provider_id="p", model_id="m", api_protocol="chat",
        probes={"tool_calling": ambiguous},
    )
    assert result.profile.features["tool_calling"] is Support.UNKNOWN
    assert result.observations[0].failure_kind == "invalid_probe_result"


@pytest.mark.asyncio
async def test_unknown_probe_name_is_rejected_instead_of_silently_ignored():
    async def probe():
        return True

    with pytest.raises(ValueError, match="unknown or invalid"):
        await CapabilityProbeRunner().run(
            provider_id="p", model_id="m", api_protocol="chat",
            probes={"tool_callng": probe},
        )


@pytest.mark.asyncio
async def test_non_callable_probe_is_rejected_before_execution():
    with pytest.raises(ValueError, match="must be callable"):
        await CapabilityProbeRunner().run(
            provider_id="p", model_id="m", api_protocol="chat",
            probes={"tool_calling": True},  # type: ignore[dict-item]
        )


@pytest.mark.parametrize("kwargs", [
    {"timeout_seconds": 0},
    {"timeout_seconds": 61},
    {"max_concurrency": 0},
    {"max_concurrency": True},
    {"max_concurrency": 1.5},
    {"max_concurrency": "2"},
    {"timeout_seconds": True},
    {"timeout_seconds": False},
    {"timeout_seconds": "1"},
    {"timeout_seconds": float("nan")},
])
def test_runner_rejects_unsafe_limits(kwargs):
    with pytest.raises(ValueError):
        CapabilityProbeRunner(**kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("provider_id", ""),
        ("provider_id", " "),
        ("model_id", ""),
        ("api_protocol", ""),
        ("provider_id", "x" * 129),
        ("model_id", "x" * 129),
        ("api_protocol", "x" * 129),
        ("context_limit", 0),
        ("context_limit", -1),
        ("context_limit", True),
        ("output_limit", 0),
        ("output_limit", -1),
        ("output_limit", False),
    ],
)
async def test_invalid_configuration_is_rejected_before_probe_execution(
    field, value
):
    called = []

    async def probe():
        called.append(True)
        return True

    kwargs = {
        "provider_id": "local",
        "model_id": "example-model",
        "api_protocol": "chat-completions",
        "probes": {"tool_calling": probe},
    }
    kwargs[field] = value

    with pytest.raises(ValueError):
        await CapabilityProbeRunner().run(**kwargs)

    assert called == []


def test_capability_profile_rejects_output_limit_above_context_limit():
    from agent_platform.provider_capabilities import CapabilityProfile

    with pytest.raises(ValueError, match="output_limit cannot exceed context_limit"):
        CapabilityProfile(
            provider_id="p",
            model_id="m",
            api_protocol="chat-completions",
            features={},
            context_limit=4096,
            output_limit=8192,
        )


@pytest.mark.asyncio
async def test_probe_runner_rejects_impossible_limits_before_calling_provider():
    called = []

    async def probe():
        called.append(True)
        return True

    with pytest.raises(ValueError, match="output_limit cannot exceed context_limit"):
        await CapabilityProbeRunner().run(
            provider_id="p",
            model_id="m",
            api_protocol="chat-completions",
            probes={"tool_calling": probe},
            context_limit=4096,
            output_limit=8192,
        )

    assert called == []

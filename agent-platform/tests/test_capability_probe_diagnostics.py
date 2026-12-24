import asyncio

from agent_platform.capability_probe import CapabilityProbeRunner, diagnostic_traces


async def test_probe_failures_become_redacted_diagnostic_traces():
    async def broken():
        raise RuntimeError("Authorization: Bearer super-secret-token")

    async def unsupported():
        return False

    run = await CapabilityProbeRunner(timeout_seconds=1).run(
        provider_id="local",
        model_id="model-a",
        api_protocol="chat_completions",
        probes={"tool_calling": broken, "streaming": unsupported},
    )
    traces = diagnostic_traces(run, task_id="task-1", timestamp_ms=123)
    assert len(traces) == 1
    trace = traces[0]
    assert trace.category.value == "provider_protocol"
    assert trace.error_code == "provider.capability_probe_failed"
    assert trace.metadata["provider_id"] == "local"
    assert trace.metadata["stage"] == "tool_calling"
    assert "super-secret-token" not in repr(trace.to_dict())


async def test_probe_timeout_becomes_timeout_trace():
    async def slow():
        await asyncio.sleep(0.1)
        return True

    run = await CapabilityProbeRunner(timeout_seconds=0.01).run(
        provider_id="local",
        model_id="model-b",
        api_protocol="chat_completions",
        probes={"streaming": slow},
    )
    traces = diagnostic_traces(run, task_id="task-2", timestamp_ms=456)
    assert len(traces) == 1
    assert traces[0].error_code == "provider.capability_probe_timeout"
    assert traces[0].metadata["stage"] == "streaming"


async def test_successful_and_unsupported_probes_do_not_create_failure_traces():
    async def supported():
        return True

    async def unsupported():
        return False

    run = await CapabilityProbeRunner().run(
        provider_id="self-hosted",
        model_id="model-c",
        api_protocol="chat_completions",
        probes={"tool_calling": supported, "streaming": unsupported},
    )
    assert diagnostic_traces(run, task_id="task-3", timestamp_ms=789) == ()

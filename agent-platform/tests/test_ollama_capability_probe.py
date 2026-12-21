from __future__ import annotations

import pytest

from agent_platform.ollama_capability_probe import profile_from_ollama_show
from agent_platform.provider_capabilities import Support


def test_ollama_show_reports_only_explicit_model_tool_capability() -> None:
    profile = profile_from_ollama_show(
        model_id="example:latest",
        response={
            "capabilities": ["completion", "tools"],
            "model_info": {"llama.context_length": 32768},
        },
    )

    assert profile.provider_id == "ollama"
    assert profile.model_id == "example:latest"
    assert profile.api_protocol == "ollama-native-chat"
    assert profile.features["tool_calling"] is Support.SUPPORTED
    assert profile.features["streaming"] is Support.UNKNOWN
    assert profile.features["responses_api"] is Support.UNKNOWN
    assert profile.context_limit == 32768


def test_absent_capabilities_remain_unknown_not_unsupported() -> None:
    profile = profile_from_ollama_show(model_id="model", response={})
    assert profile.features["tool_calling"] is Support.UNKNOWN
    assert profile.context_limit is None


def test_explicit_missing_tools_capability_is_unsupported() -> None:
    profile = profile_from_ollama_show(
        model_id="model", response={"capabilities": ["completion"]}
    )
    assert profile.features["tool_calling"] is Support.UNSUPPORTED


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([False], Support.UNSUPPORTED),
        ([True], Support.SUPPORTED),
        (["low", "high"], Support.SUPPORTED),
        ([False, "medium"], Support.SUPPORTED),
    ],
)
def test_ollama_thinking_values_distinguish_disabled_from_controls(values, expected) -> None:
    profile = profile_from_ollama_show(
        model_id="model", response={"thinking": {"values": values}},
    )
    assert profile.features["reasoning_controls"] is expected


@pytest.mark.parametrize("response", [
    None,
    [],
    {"capabilities": "tools"},
    {"capabilities": ["tools", 1]},
    {"model_info": []},
    {"model_info": {"llama.context_length": True}},
    {"model_info": {"llama.context_length": 0}},
    {"model_info": {"a.context_length": 4096, "b.context_length": 8192}},
])
def test_malformed_ollama_metadata_fails_closed(response) -> None:
    with pytest.raises(ValueError):
        profile_from_ollama_show(model_id="model", response=response)


def test_invalid_model_id_is_rejected() -> None:
    with pytest.raises(ValueError):
        profile_from_ollama_show(model_id=" ", response={})


@pytest.mark.asyncio
async def test_loopback_fetch_posts_exact_model_and_reads_capability_metadata() -> None:
    import httpx

    from agent_platform.ollama_capability_probe import fetch_ollama_capability_profile

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = request.read()
        return httpx.Response(200, json={
            "capabilities": ["completion", "tools"],
            "model_info": {"llama.context_length": 65536},
            "thinking": {"values": ["low", "high"], "default": "low"},
        })

    profile = await fetch_ollama_capability_profile(
        model_id="qwen:test",
        transport=httpx.MockTransport(handler),
    )

    assert seen["url"] == "http://127.0.0.1:11434/api/show"
    assert seen["body"] == b'{"model":"qwen:test","verbose":false}'
    assert profile.features["tool_calling"] is Support.SUPPORTED
    assert profile.features["reasoning_controls"] is Support.SUPPORTED
    assert profile.context_limit == 65536


@pytest.mark.asyncio
@pytest.mark.parametrize("base_url", [
    "https://127.0.0.1:11434",
    "http://localhost:11434",
    "http://127.0.0.1:11434/other",
    "http://user:secret@127.0.0.1:11434",
    "http://192.0.2.1:11434",
    "http://127.0.0.1:11434?token=secret",
    "http://127.0.0.1:11434#fragment",
])
async def test_loopback_fetch_rejects_unsafe_endpoints_before_transport(base_url) -> None:
    import httpx

    from agent_platform.ollama_capability_probe import fetch_ollama_capability_profile

    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    with pytest.raises(ValueError):
        await fetch_ollama_capability_profile(
            model_id="model", base_url=base_url, transport=httpx.MockTransport(handler)
        )
    assert called is False


@pytest.mark.asyncio
async def test_loopback_fetch_rejects_redirects_and_malformed_json() -> None:
    import httpx

    from agent_platform.ollama_capability_probe import fetch_ollama_capability_profile

    for response in (
        httpx.Response(302, headers={"Location": "http://127.0.0.1:11434/other"}),
        httpx.Response(200, content=b"not-json"),
    ):
        with pytest.raises(ValueError):
            await fetch_ollama_capability_profile(
                model_id="model",
                transport=httpx.MockTransport(lambda request, r=response: r),
            )


@pytest.mark.asyncio
async def test_loopback_fetch_enforces_response_size_limit() -> None:
    import httpx

    from agent_platform.ollama_capability_probe import fetch_ollama_capability_profile

    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=b"x" * (256 * 1024 + 1))
    )
    with pytest.raises(ValueError, match="size limit"):
        await fetch_ollama_capability_profile(model_id="model", transport=transport)


@pytest.mark.asyncio
@pytest.mark.parametrize("timeout", [0, -1, 15.1, 10**10000, float("inf"), float("nan"), True, "2"])
async def test_loopback_fetch_rejects_unbounded_timeout(timeout) -> None:
    from agent_platform.ollama_capability_probe import fetch_ollama_capability_profile

    with pytest.raises(ValueError):
        await fetch_ollama_capability_profile(model_id="model", timeout_seconds=timeout)


@pytest.mark.asyncio
async def test_loopback_fetch_formats_ipv6_literal_correctly() -> None:
    import httpx

    from agent_platform.ollama_capability_probe import fetch_ollama_capability_profile

    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, json={"capabilities": ["completion"]}
        )
    )
    profile = await fetch_ollama_capability_profile(
        model_id="model", base_url="http://[::1]:11434", transport=transport
    )
    assert profile.model_id == "model"

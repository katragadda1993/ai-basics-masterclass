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

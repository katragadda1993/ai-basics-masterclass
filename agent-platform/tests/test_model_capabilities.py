from __future__ import annotations

import pytest

from agent_platform.models.capabilities import ollama_profile, unknown


def test_unknown_profile_never_assumes_support() -> None:
    profile = unknown("custom", "model-x", "openai-compatible")
    assert profile.tool_calling.supported is None
    assert profile.tool_calling.evidence == "unknown"
    assert profile.context_length is None


def test_ollama_profile_uses_reported_capabilities_and_context() -> None:
    profile = ollama_profile(
        "example:latest",
        {
            "capabilities": ["completion", "tools"],
            "model_info": {"example.context_length": 32768},
        },
    )
    assert profile.tool_calling.supported is True
    assert profile.tool_calling.evidence == "observed"
    assert profile.context_length == 32768
    assert profile.responses_api.supported is False
    assert "example:latest" == profile.model_id


@pytest.mark.parametrize("payload", [None, [], "bad", {"capabilities": "tools"}])
def test_malformed_probe_payload_fails_closed(payload: object) -> None:
    with pytest.raises(ValueError):
        ollama_profile("model", payload)

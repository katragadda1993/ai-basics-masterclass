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
    assert profile.tool_calling.evidence == "declared"
    assert profile.streaming.supported is None
    assert profile.streaming.evidence == "unknown"
    assert profile.context_length == 32768
    assert profile.responses_api.supported is False
    assert "example:latest" == profile.model_id


@pytest.mark.parametrize("payload", [None, [], "bad", {"capabilities": "tools"}])
def test_malformed_probe_payload_fails_closed(payload: object) -> None:
    with pytest.raises(ValueError):
        ollama_profile("model", payload)



@pytest.mark.parametrize("context_length", [True, False, 0, -1, "32768", None])
def test_invalid_context_metadata_is_not_coerced_to_a_limit(context_length: object) -> None:
    profile = ollama_profile(
        "example:latest",
        {
            "capabilities": ["completion"],
            "model_info": {"example.context_length": context_length},
        },
    )
    assert profile.context_length is None


def test_malformed_model_info_fails_closed() -> None:
    with pytest.raises(ValueError, match="model_info"):
        ollama_profile("example:latest", {"capabilities": [], "model_info": []})


def test_conflicting_context_metadata_is_not_overstated() -> None:
    profile = ollama_profile(
        "example:latest",
        {
            "capabilities": ["completion"],
            "model_info": {
                "example.text.context_length": 32768,
                "example.vision.context_length": 8192,
            },
        },
    )
    assert profile.context_length is None

def test_profile_hash_is_stable_and_changes_with_capabilities() -> None:
    first = ollama_profile(
        "example:latest",
        {"capabilities": ["completion", "tools"], "model_info": {"example.context_length": 32768}},
    )
    reordered = ollama_profile(
        "example:latest",
        {"model_info": {"example.context_length": 32768}, "capabilities": ["completion", "tools"]},
    )
    changed = ollama_profile(
        "example:latest",
        {"capabilities": ["completion"], "model_info": {"example.context_length": 32768}},
    )
    assert first.profile_hash == reordered.profile_hash
    assert first.profile_hash != changed.profile_hash
    assert len(first.profile_hash) == 64

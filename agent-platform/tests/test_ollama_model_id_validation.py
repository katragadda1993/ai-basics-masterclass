from __future__ import annotations

import pytest

from agent_platform.ollama_capability_probe import profile_from_ollama_show


@pytest.mark.parametrize(
    "model_id",
    [
        "",
        " ",
        " model:latest",
        "model:latest ",
        "model\nlatest",
        "model\x00latest",
        "x" * 257,
    ],
)
def test_ollama_model_identifier_rejects_noncanonical_values(model_id: str) -> None:
    with pytest.raises(ValueError, match="canonical"):
        profile_from_ollama_show(model_id=model_id, response={})


def test_ollama_model_identifier_preserves_exact_valid_identifier() -> None:
    profile = profile_from_ollama_show(model_id="model:latest", response={})
    assert profile.model_id == "model:latest"

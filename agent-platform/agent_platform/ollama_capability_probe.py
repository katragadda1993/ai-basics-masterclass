"""Conservative capability evidence extracted from Ollama's native /api/show.

Only model-declared tool support is inferred. Transport features and other
capabilities remain unknown until exercised by dedicated contract probes.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from agent_platform.provider_capabilities import CapabilityProfile, profile_from_probe


def profile_from_ollama_show(*, model_id: str, response: Any) -> CapabilityProfile:
    """Build a tri-state profile from one validated Ollama /api/show response.

    Ollama's `capabilities` list is model metadata, not proof that a particular
    client/provider tool loop works. The host must still run its tool-call
    contract tests before enabling autonomous dispatch.
    """
    if not isinstance(model_id, str) or not model_id.strip() or len(model_id) > 256:
        raise ValueError("model_id must be a non-empty exact model identifier")
    if not isinstance(response, Mapping):
        raise ValueError("Ollama show response must be an object")

    capabilities = response.get("capabilities")
    if capabilities is not None and (
        not isinstance(capabilities, list)
        or any(not isinstance(item, str) for item in capabilities)
    ):
        raise ValueError("Ollama capabilities must be a list of strings")

    evidence: dict[str, object] = {}
    if capabilities is not None:
        evidence["tool_calling"] = "tools" in capabilities

    model_info = response.get("model_info")
    context_limit = None
    if model_info is not None:
        if not isinstance(model_info, Mapping):
            raise ValueError("Ollama model_info must be an object")
        candidates = [
            value for key, value in model_info.items()
            if isinstance(key, str) and key.endswith(".context_length")
        ]
        if len(candidates) > 1:
            raise ValueError("Ollama model_info has ambiguous context length metadata")
        if candidates:
            value = candidates[0]
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("Ollama context length metadata must be a positive integer")
            context_limit = value

    return profile_from_probe(
        provider_id="ollama",
        model_id=model_id,
        api_protocol="ollama-native-chat",
        evidence=evidence,
        context_limit=context_limit,
    )

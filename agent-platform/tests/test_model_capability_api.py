"""HTTP contract tests for local model capability discovery.

These tests prove the API only probes an exact installed model and that metadata
is returned as evidence-qualified capabilities rather than assumed API support.
"""
from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from agent_platform.api import app as app_module
from agent_platform.api.app import app


client = TestClient(app)


def test_capability_probe_requires_exact_installed_model(monkeypatch: Any) -> None:
    calls: list[str] = []

    async def list_models() -> list[str]:
        return ["qwen2.5:7b"]

    async def show_model(model: str) -> dict[str, object]:
        calls.append(model)
        return {"capabilities": ["completion", "tools"], "model_info": {"qwen.context_length": 32768}}

    monkeypatch.setattr(app_module.provider, "list_models", list_models)
    monkeypatch.setattr(app_module.provider, "show_model", show_model)

    response = client.get("/v1/models/unknown%3Alatest/capabilities")

    assert response.status_code == 404
    assert calls == []


def test_capability_probe_returns_evidence_and_does_not_overclaim(monkeypatch: Any) -> None:
    async def list_models() -> list[str]:
        return ["qwen2.5:7b"]

    async def show_model(model: str) -> dict[str, object]:
        assert model == "qwen2.5:7b"
        return {"capabilities": ["completion", "tools"], "model_info": {"qwen.context_length": 32768}}

    monkeypatch.setattr(app_module.provider, "list_models", list_models)
    monkeypatch.setattr(app_module.provider, "show_model", show_model)

    response = client.get("/v1/models/qwen2.5%3A7b/capabilities")

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "ollama"
    assert payload["model_id"] == "qwen2.5:7b"
    assert payload["context_length"] == 32768
    assert payload["tool_calling"] == {
        "supported": True,
        "evidence": "declared",
        "detail": "Reported by Ollama model metadata; runtime contract test still required",
    }
    assert payload["streaming"]["supported"] is None
    assert payload["parallel_tool_calls"]["supported"] is None
    assert payload["responses_api"]["supported"] is False


def test_capability_probe_maps_provider_unavailable_to_503(monkeypatch: Any) -> None:
    async def list_models() -> list[str]:
        from agent_platform.models.ollama import ProviderError

        raise ProviderError("Cannot reach Ollama.")

    monkeypatch.setattr(app_module.provider, "list_models", list_models)

    response = client.get("/v1/models/qwen2.5%3A7b/capabilities")

    assert response.status_code == 503
    assert response.json()["detail"] == "Cannot reach Ollama."


def test_capability_probe_rejects_malformed_metadata(monkeypatch: Any) -> None:
    async def list_models() -> list[str]:
        return ["qwen2.5:7b"]

    async def show_model(model: str) -> dict[str, object]:
        return {"capabilities": "tools"}

    monkeypatch.setattr(app_module.provider, "list_models", list_models)
    monkeypatch.setattr(app_module.provider, "show_model", show_model)

    response = client.get("/v1/models/qwen2.5%3A7b/capabilities")

    assert response.status_code == 502
    assert response.json()["detail"] == "Ollama returned invalid model metadata."

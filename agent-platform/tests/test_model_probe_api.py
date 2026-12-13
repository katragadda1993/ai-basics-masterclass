from __future__ import annotations

import pytest
from fastapi import HTTPException

from agent_platform.api import app as api


@pytest.mark.asyncio
async def test_capability_endpoint_probes_only_installed_local_model(monkeypatch: pytest.MonkeyPatch) -> None:
    async def models() -> list[str]:
        return ["qwen2.5:7b"]

    async def show(model: str) -> dict[str, object]:
        assert model == "qwen2.5:7b"
        return {"capabilities": ["completion", "tools"], "model_info": {"x.context_length": 32768}}

    monkeypatch.setattr(api.provider, "list_models", models)
    monkeypatch.setattr(api.provider, "show_model", show)
    result = await api.inspect_model_capabilities("qwen2.5:7b")
    assert result["provider"] == "ollama"
    assert result["tool_calling"]["supported"] is True
    assert result["context_length"] == 32768


@pytest.mark.asyncio
async def test_capability_endpoint_rejects_uninstalled_model(monkeypatch: pytest.MonkeyPatch) -> None:
    async def models() -> list[str]:
        return ["installed"]

    async def forbidden_show(model: str) -> dict[str, object]:
        raise AssertionError("must not probe an uninstalled model")

    monkeypatch.setattr(api.provider, "list_models", models)
    monkeypatch.setattr(api.provider, "show_model", forbidden_show)
    with pytest.raises(HTTPException) as error:
        await api.inspect_model_capabilities("not-installed")
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_capability_endpoint_fails_closed_on_malformed_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    async def models() -> list[str]:
        return ["installed"]

    async def malformed(model: str) -> dict[str, object]:
        return {"capabilities": "tools"}

    monkeypatch.setattr(api.provider, "list_models", models)
    monkeypatch.setattr(api.provider, "show_model", malformed)
    with pytest.raises(HTTPException) as error:
        await api.inspect_model_capabilities("installed")
    assert error.value.status_code == 502

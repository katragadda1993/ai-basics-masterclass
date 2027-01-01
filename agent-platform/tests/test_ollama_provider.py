from __future__ import annotations

import json

import httpx
import pytest

from agent_platform.ollama_provider import (
    OllamaChatProvider,
    OllamaConfig,
    OllamaTransportError,
)
from agent_platform.provider_contracts import ProviderProtocolError


def test_config_requires_literal_loopback_http():
    for url in (
        "https://127.0.0.1:11434",
        "http://localhost:11434",
        "http://0.0.0.0:11434",
        "http://127.0.0.1:11434?token=secret",
        "http://user:pass@127.0.0.1:11434",
    ):
        with pytest.raises(ValueError):
            OllamaConfig(base_url=url)


@pytest.mark.asyncio
async def test_chat_normalizes_tool_calls_and_preserves_exact_arguments():
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["model"] == "exact-model"
        assert body["stream"] is False
        return httpx.Response(200, json={
            "done": True,
            "message": {
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "function": {
                        "name": "read_file",
                        "arguments": {"path": "README.md"},
                    }
                }],
            },
        })

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OllamaChatProvider(client=client)
    try:
        turn = await provider.chat(
            model="exact-model",
            messages=[{"role": "user", "content": "Read README"}],
        )
    finally:
        await client.aclose()
    assert turn.tool_calls[0].call_id == "ollama-0"
    assert turn.tool_calls[0].name == "read_file"
    assert turn.tool_calls[0].arguments == {"path": "README.md"}
    assert turn.finish_reason == "tool_calls"


@pytest.mark.asyncio
async def test_chat_rejects_malformed_tool_arguments():
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json={
            "message": {"role": "assistant", "tool_calls": [{
                "function": {"name": "read_file", "arguments": ["bad"]}
            }]}
        })
    ))
    provider = OllamaChatProvider(client=client)
    try:
        with pytest.raises(ProviderProtocolError):
            await provider.chat(
                model="m", messages=[{"role": "user", "content": "x"}]
            )
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_http_error_is_sanitized():
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(401, text="Authorization: Bearer secret")
    ))
    provider = OllamaChatProvider(client=client)
    try:
        with pytest.raises(OllamaTransportError) as error:
            await provider.chat(
                model="m", messages=[{"role": "user", "content": "x"}]
            )
    finally:
        await client.aclose()
    assert "secret" not in str(error.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("done", [None, False, "true", 0])
async def test_chat_rejects_missing_or_invalid_completion_marker(done):
    payload = {"message": {"role": "assistant", "content": "partial"}}
    if done is not None:
        payload["done"] = done
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json=payload)
    ))
    provider = OllamaChatProvider(client=client)
    try:
        with pytest.raises(ProviderProtocolError, match="incomplete"):
            await provider.chat(
                model="m", messages=[{"role": "user", "content": "x"}]
            )
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_local_only_provider_rejects_ollama_cloud_model_before_network():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"done": True, "message": {"role": "assistant"}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OllamaChatProvider(client=client)
    try:
        with pytest.raises(ValueError, match="cloud models"):
            await provider.chat(
                model="gemma4:cloud",
                messages=[{"role": "user", "content": "private prompt"}],
            )
    finally:
        await client.aclose()
    assert calls == 0

from __future__ import annotations

import json

import httpx
import pytest

from agent_platform.ollama_provider import OllamaConfig, OllamaTransportError
from agent_platform.ollama_streaming import stream_chat
from agent_platform.provider_contracts import ProviderProtocolError


@pytest.mark.asyncio
async def test_stream_chat_assembles_content_and_tool_calls():
    chunks = [
        {"message": {"role": "assistant", "content": "checking "}, "done": False},
        {
            "message": {
                "role": "assistant",
                "content": "files",
                "tool_calls": [{
                    "function": {"name": "read_file", "arguments": {"path": "README.md"}}
                }],
            },
            "done": False,
        },
        {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop"},
    ]
    body = "\\n".join(json.dumps(chunk) for chunk in chunks) + "\\n"

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        assert json.loads(request.content)["stream"] is True
        return httpx.Response(200, text=body)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        turn = await stream_chat(
            config=OllamaConfig(), model="exact-model",
            messages=[{"role": "user", "content": "inspect"}], client=client,
        )
    finally:
        await client.aclose()
    assert turn.content == "checking files"
    assert len(turn.tool_calls) == 1
    assert turn.tool_calls[0].call_id == "ollama-stream-0"
    assert turn.tool_calls[0].name == "read_file"
    assert turn.tool_calls[0].arguments == {"path": "README.md"}
    assert turn.finish_reason == "tool_calls"


@pytest.mark.asyncio
async def test_stream_chat_rejects_truncated_stream():
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(
            200, text=json.dumps({"message": {"role": "assistant", "content": "partial"}})
        )
    ))
    try:
        with pytest.raises(ProviderProtocolError, match="before its final done"):
            await stream_chat(
                config=OllamaConfig(), model="m",
                messages=[{"role": "user", "content": "x"}], client=client,
            )
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_stream_chat_enforces_line_and_total_budgets():
    body = json.dumps({
        "message": {"role": "assistant", "content": "too long"}, "done": True
    })
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, text=body)
    ))
    try:
        with pytest.raises(ProviderProtocolError, match="byte limit"):
            await stream_chat(
                config=OllamaConfig(), model="m",
                messages=[{"role": "user", "content": "x"}],
                client=client, max_line_bytes=8,
            )
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_stream_chat_sanitizes_http_errors():
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(503, text="token=private-secret")
    ))
    try:
        with pytest.raises(OllamaTransportError) as error:
            await stream_chat(
                config=OllamaConfig(), model="m",
                messages=[{"role": "user", "content": "x"}], client=client,
            )
    finally:
        await client.aclose()
    assert "private-secret" not in str(error.value)


@pytest.mark.asyncio
async def test_stream_chat_rejects_oversized_unterminated_record():
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(
            200, content=b'{"message":' + b"x" * 4096
        )
    ))
    try:
        with pytest.raises(ProviderProtocolError, match="byte limit"):
            await stream_chat(
                config=OllamaConfig(), model="m",
                messages=[{"role": "user", "content": "x"}],
                client=client, max_line_bytes=128,
            )
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_stream_chat_accepts_json_records_split_across_byte_chunks():
    class SplitStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"message":{"role":"assistant","content":"hel'
            yield b'lo"},"done":false}\\n{"message":{"role":"assistant","content":""},"done":true}\\n'

    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, stream=SplitStream())
    ))
    try:
        turn = await stream_chat(
            config=OllamaConfig(), model="m",
            messages=[{"role": "user", "content": "x"}], client=client,
        )
    finally:
        await client.aclose()
    assert turn.content == "hello"

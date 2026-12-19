"""Bounded NDJSON streaming adapter for the native Ollama chat API.

Ollama streams JSON objects, not SSE. This adapter assembles the native message
chunks into the provider-neutral turn contract and never executes returned tools.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import httpx

from agent_platform.ollama_provider import OllamaConfig, OllamaTransportError
from agent_platform.provider_contracts import (
    NormalizedAssistantTurn,
    ProviderProtocolError,
    normalize_chat_completion,
)


async def stream_chat(
    *,
    config: OllamaConfig,
    model: str,
    messages: list[Mapping[str, Any]],
    tools: list[Mapping[str, Any]] | None = None,
    client: httpx.AsyncClient | None = None,
    max_chunks: int = 4096,
    max_line_bytes: int = 1_048_576,
    max_total_bytes: int = 8_388_608,
) -> NormalizedAssistantTurn:
    """Consume bounded Ollama NDJSON chunks and return one normalized turn.

    Ollama's native stream uses one JSON object per line. Tool calls are
    accumulated in arrival order. This deliberately does not execute tools;
    callers must route the normalized result through the shared invocation gate.
    """
    if not isinstance(model, str) or not model.strip() or len(model) > 256:
        raise ValueError("model must be a non-empty exact model identifier")
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a non-empty list")
    for name, value, maximum in (
        ("max_chunks", max_chunks, 65536),
        ("max_line_bytes", max_line_bytes, 8_388_608),
        ("max_total_bytes", max_total_bytes, 67_108_864),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or not 0 < value <= maximum:
            raise ValueError(f"{name} is outside its permitted range")

    payload: dict[str, Any] = {"model": model, "messages": messages, "stream": True}
    if tools is not None:
        payload["tools"] = tools

    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=config.timeout_seconds)
    content: list[str] = []
    calls: list[dict[str, Any]] = []
    total_bytes = 0
    chunk_count = 0
    done_reason: str | None = None
    saw_done = False
    try:
        async with http.stream(
            "POST",
            config.base_url.rstrip("/") + "/api/chat",
            json=payload,
            headers={"Accept": "application/x-ndjson, application/json"},
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line:
                    continue
                encoded = line.encode("utf-8")
                chunk_count += 1
                total_bytes += len(encoded)
                if chunk_count > max_chunks:
                    raise ProviderProtocolError("Ollama stream chunk limit exceeded")
                if len(encoded) > max_line_bytes or total_bytes > max_total_bytes:
                    raise ProviderProtocolError("Ollama stream byte limit exceeded")
                if saw_done:
                    raise ProviderProtocolError("Ollama stream contains data after done")
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ProviderProtocolError("Ollama stream contains invalid JSON") from exc
                if not isinstance(chunk, Mapping):
                    raise ProviderProtocolError("Ollama stream chunk must be an object")
                message = chunk.get("message")
                if not isinstance(message, Mapping) or message.get("role") != "assistant":
                    raise ProviderProtocolError("Ollama stream assistant message is missing")
                text = message.get("content")
                if text is not None:
                    if not isinstance(text, str):
                        raise ProviderProtocolError("Ollama stream content must be text")
                    content.append(text)
                raw_calls = message.get("tool_calls", [])
                if not isinstance(raw_calls, list):
                    raise ProviderProtocolError("Ollama stream tool_calls must be a list")
                for raw in raw_calls:
                    if not isinstance(raw, Mapping):
                        raise ProviderProtocolError("Ollama stream tool call must be an object")
                    function = raw.get("function")
                    if not isinstance(function, Mapping):
                        raise ProviderProtocolError("Ollama stream function is missing")
                    name, arguments = function.get("name"), function.get("arguments")
                    if not isinstance(name, str) or not name.strip():
                        raise ProviderProtocolError("Ollama stream function name is invalid")
                    if not isinstance(arguments, Mapping):
                        raise ProviderProtocolError("Ollama stream arguments must be an object")
                    calls.append({
                        "id": f"ollama-stream-{len(calls)}",
                        "type": "function",
                        "function": {
                            "name": name,
                            "arguments": json.dumps(dict(arguments), separators=(",", ":")),
                        },
                    })
                if chunk.get("done") is True:
                    reason = chunk.get("done_reason")
                    if reason is not None and not isinstance(reason, str):
                        raise ProviderProtocolError("Ollama done_reason must be text or null")
                    done_reason = reason
                    saw_done = True
    except httpx.TimeoutException as exc:
        raise OllamaTransportError("Ollama streaming request timed out") from exc
    except httpx.HTTPStatusError as exc:
        raise OllamaTransportError(f"Ollama returned HTTP {exc.response.status_code}") from exc
    except httpx.HTTPError as exc:
        raise OllamaTransportError("Ollama streaming request failed") from exc
    finally:
        if owns_client:
            await http.aclose()

    if not saw_done:
        raise ProviderProtocolError("Ollama stream ended before its final done chunk")
    return normalize_chat_completion({
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "".join(content) or None,
                "tool_calls": calls,
            },
            "finish_reason": "tool_calls" if calls else (done_reason or "stop"),
        }]
    })

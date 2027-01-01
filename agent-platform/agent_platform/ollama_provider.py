"""Minimal local Ollama /api/chat adapter with strict response normalization.

This adapter intentionally supports only loopback HTTP endpoints. Remote gateways
need a separately reviewed provider policy rather than silently weakening local-only
mode. HTTP errors are sanitized; response bodies and request headers are never logged.
"""
from __future__ import annotations

import json
import ipaddress
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urlsplit

import httpx

from agent_platform.provider_contracts import (
    NormalizedAssistantTurn,
    ProviderProtocolError,
    normalize_chat_completion,
)


class OllamaTransportError(RuntimeError):
    """Sanitized transport or HTTP failure from the local Ollama endpoint."""


@dataclass(frozen=True, slots=True)
class OllamaConfig:
    base_url: str = "http://127.0.0.1:11434"
    timeout_seconds: float = 60.0

    def __post_init__(self) -> None:
        parsed = urlsplit(self.base_url)
        if (
            parsed.scheme != "http"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise ValueError("Ollama must use a plain loopback HTTP base URL")
        try:
            address = ipaddress.ip_address(parsed.hostname)
        except ValueError as exc:
            raise ValueError("Ollama hostname must be a literal loopback IP") from exc
        if not address.is_loopback:
            raise ValueError("Ollama endpoint must resolve from a literal loopback IP")
        if isinstance(self.timeout_seconds, bool) or not 0 < self.timeout_seconds <= 300:
            raise ValueError("timeout_seconds must be in (0, 300]")


class OllamaChatProvider:
    """Call local Ollama non-streaming chat and normalize tool-call responses."""

    def __init__(
        self,
        config: OllamaConfig = OllamaConfig(),
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config
        self._client = client

    async def chat(
        self,
        *,
        model: str,
        messages: list[Mapping[str, Any]],
        tools: list[Mapping[str, Any]] | None = None,
    ) -> NormalizedAssistantTurn:
        if not isinstance(model, str) or not model.strip() or len(model) > 256:
            raise ValueError("model must be a non-empty exact model identifier")
        if model.strip().lower().endswith(":cloud"):
            raise ValueError("Ollama cloud models are not permitted by the local-only provider")
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages must be a non-empty list")
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
        }
        if tools is not None:
            payload["tools"] = tools
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self.config.timeout_seconds)
        try:
            response = await client.post(
                self.config.base_url.rstrip("/") + "/api/chat",
                json=payload,
                headers={"Accept": "application/json"},
            )
            response.raise_for_status()
            try:
                data = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                raise ProviderProtocolError("Ollama returned invalid JSON") from exc
        except httpx.TimeoutException as exc:
            raise OllamaTransportError("Ollama request timed out") from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaTransportError(
                f"Ollama returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaTransportError("Ollama request failed") from exc
        finally:
            if owns_client:
                await client.aclose()

        if not isinstance(data, Mapping):
            raise ProviderProtocolError("Ollama response must be an object")
        if data.get("done") is not True:
            raise ProviderProtocolError("Ollama non-streaming response is incomplete")
        message = data.get("message")
        if not isinstance(message, Mapping) or message.get("role") != "assistant":
            raise ProviderProtocolError("Ollama assistant message is missing")
        raw_calls = message.get("tool_calls", [])
        if not isinstance(raw_calls, list):
            raise ProviderProtocolError("Ollama tool_calls must be a list")
        normalized_calls: list[dict[str, Any]] = []
        for index, call in enumerate(raw_calls):
            if not isinstance(call, Mapping):
                raise ProviderProtocolError("Ollama tool call must be an object")
            function = call.get("function")
            if not isinstance(function, Mapping):
                raise ProviderProtocolError("Ollama tool function is missing")
            name, arguments = function.get("name"), function.get("arguments")
            if not isinstance(name, str) or not name.strip() or not isinstance(arguments, Mapping):
                raise ProviderProtocolError("Ollama tool function is malformed")
            normalized_calls.append({
                "id": f"ollama-{index}",
                "type": "function",
                "function": {
                    "name": name,
                    "arguments": json.dumps(dict(arguments), separators=(",", ":")),
                },
            })
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            raise ProviderProtocolError("Ollama assistant content must be text or null")
        done_reason = data.get("done_reason")
        finish_reason = "tool_calls" if normalized_calls else (
            done_reason if isinstance(done_reason, str) else "stop"
        )
        return normalize_chat_completion({
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": content,
                    "tool_calls": normalized_calls,
                },
                "finish_reason": finish_reason,
            }]
        })

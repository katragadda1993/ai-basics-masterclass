"""Conservative capability evidence from Ollama's native API.

The metadata adapter is pure. The optional HTTP helper is deliberately loopback-only:
it cannot follow redirects, inherit proxy settings, or send repository/prompt data.
"""
from __future__ import annotations

import ipaddress
import json
import math
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx

from agent_platform.provider_capabilities import CapabilityProfile, profile_from_probe


_MAX_RESPONSE_BYTES = 256 * 1024


def profile_from_ollama_show(*, model_id: str, response: Any) -> CapabilityProfile:
    """Build a tri-state profile from one validated Ollama /api/show response.

    Ollama's capabilities list is model metadata, not proof that a particular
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

    thinking = response.get("thinking")
    if thinking is not None:
        if not isinstance(thinking, Mapping):
            raise ValueError("Ollama thinking metadata must be an object")
        values = thinking.get("values")
        if values is not None and (
            not isinstance(values, list)
            or not values
            or any(not isinstance(item, (str, bool)) for item in values)
        ):
            raise ValueError("Ollama thinking values must be a non-empty list")
        if values is not None:
            # Ollama documents [false] as an explicit no-thinking capability.
            # A list containing a named level or True advertises a real control.
            evidence["reasoning_controls"] = any(value is not False for value in values)

    return profile_from_probe(
        provider_id="ollama",
        model_id=model_id,
        api_protocol="ollama-native-chat",
        evidence=evidence,
        context_limit=context_limit,
    )


def _validated_loopback_url(base_url: str) -> str:
    if not isinstance(base_url, str) or len(base_url) > 512:
        raise ValueError("Ollama base URL must be a bounded loopback URL")
    parsed = urlsplit(base_url)
    if (
        parsed.scheme != "http"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
        or not parsed.hostname
    ):
        raise ValueError("Ollama probe only permits a plain HTTP loopback origin")
    try:
        address = ipaddress.ip_address(parsed.hostname)
    except ValueError as exc:
        raise ValueError("Ollama probe requires a literal loopback IP address") from exc
    if not address.is_loopback:
        raise ValueError("Ollama probe target must be a loopback IP address")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Ollama probe URL has an invalid port") from exc
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Ollama probe URL has an invalid port")
    host = f"[{address.compressed}]" if address.version == 6 else address.compressed
    return f"http://{host}" + (f":{port}" if port else "")


async def fetch_ollama_capability_profile(
    *,
    model_id: str,
    base_url: str = "http://127.0.0.1:11434",
    timeout_seconds: float = 5.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> CapabilityProfile:
    """Fetch /api/show from a literal loopback endpoint and normalize its metadata.

    The optional transport exists for deterministic contract tests. Credentials,
    prompts, repository paths and tool results are never accepted or transmitted.
    """
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not 0.1 <= timeout_seconds <= 15
        or not math.isfinite(timeout_seconds)
    ):
        raise ValueError("timeout_seconds must be finite and within [0.1, 15]")
    origin = _validated_loopback_url(base_url)
    if not isinstance(model_id, str) or not model_id.strip() or len(model_id) > 256:
        raise ValueError("model_id must be a non-empty exact model identifier")

    timeout = httpx.Timeout(timeout_seconds)
    async with httpx.AsyncClient(
        base_url=origin,
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        transport=transport,
    ) as client:
        try:
            async with client.stream(
                "POST", "/api/show", json={"model": model_id, "verbose": False},
                headers={"Accept": "application/json"},
            ) as response:
                if response.status_code < 200 or response.status_code >= 300:
                    raise ValueError(f"Ollama /api/show returned HTTP {response.status_code}")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > _MAX_RESPONSE_BYTES:
                        raise ValueError("Ollama /api/show response exceeded the size limit")
        except httpx.TimeoutException as exc:
            raise ValueError("Ollama /api/show request timed out") from exc
        except httpx.HTTPError as exc:
            # Avoid surfacing request URLs, headers or proxy details.
            raise ValueError("Ollama /api/show request failed") from exc

    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Ollama /api/show returned malformed JSON") from exc
    return profile_from_ollama_show(model_id=model_id, response=payload)

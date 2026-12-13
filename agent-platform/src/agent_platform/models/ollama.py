"""Ollama adapter with loopback-only networking and bounded requests."""

import ipaddress
from urllib.parse import urlparse

import httpx

from agent_platform.core.config import Settings


class ProviderError(RuntimeError):
    """A safe, user-displayable local model provider failure."""


def _validate_loopback_url(value: str) -> str:
    parsed = urlparse(value)
    if (
        parsed.scheme != "http"
        or not parsed.hostname
        or parsed.query
        or parsed.fragment
    ):
        raise ProviderError("Ollama must use a plain HTTP loopback URL without query parameters.")
    host = parsed.hostname.lower()
    try:
        is_loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_loopback = host == "localhost"
    if not is_loopback or parsed.username or parsed.password or parsed.path not in ("", "/"):
        raise ProviderError("Ollama URL must point directly to localhost or a loopback IP.")
    return value.rstrip("/")


class OllamaProvider:
    """Minimal Ollama chat and model-discovery client."""

    def __init__(self, settings: Settings) -> None:
        self.base_url = _validate_loopback_url(settings.ollama_base_url)
        self.timeout = httpx.Timeout(90.0, connect=3.0)

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, follow_redirects=False, trust_env=False
            ) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                payload = response.json()
            models = payload.get("models", [])
            return sorted(
                item["name"]
                for item in models
                if isinstance(item, dict) and isinstance(item.get("name"), str)
            )
        except (httpx.HTTPError, ValueError, KeyError, AttributeError) as exc:
            raise ProviderError("Cannot reach Ollama. Start Ollama and check its local URL.") from exc

    async def show_model(self, model: str) -> dict[str, object]:
        """Fetch local model metadata without sending a prompt or executing model code."""
        if not model or len(model) > 200:
            raise ProviderError("A valid local model name is required.")
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, follow_redirects=False, trust_env=False
            ) as client:
                response = await client.post(
                    f"{self.base_url}/api/show",
                    json={"model": model},
                )
                response.raise_for_status()
                payload = response.json()
            if not isinstance(payload, dict):
                raise ProviderError("Ollama returned invalid model metadata.")
            return payload
        except ProviderError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(
                "Cannot inspect local model metadata. Check Ollama status and model availability."
            ) from exc

    async def chat(self, model: str, prompt: str) -> str:
        if not model or len(model) > 200:
            raise ProviderError("A valid local model name is required.")
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, follow_redirects=False, trust_env=False
            ) as client:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                    },
                )
                response.raise_for_status()
                payload = response.json()
            content = payload.get("message", {}).get("content")
            if not isinstance(content, str) or not content.strip():
                raise ProviderError("Ollama returned an empty or invalid response.")
            return content
        except ProviderError:
            raise
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            raise ProviderError(
                "Local model request failed. Check the model name, Ollama status and available memory."
            ) from exc

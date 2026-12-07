import os
from urllib.parse import urlsplit
from typing import Any

import httpx


class ModelProviderError(RuntimeError):
    pass


def validate_model_endpoint(base_url: str, local_only: bool = True) -> str:
    """Fail closed when local-only mode is selected and the endpoint is not local."""
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ModelProviderError("Model endpoint must be an absolute HTTP(S) URL")
    if parsed.username or parsed.password:
        raise ModelProviderError("Credentials must not be embedded in the model endpoint URL")
    if local_only:
        allowed = {
            item.strip().lower()
            for item in os.getenv(
                "LOCAL_MODEL_HOST_ALLOWLIST",
                "localhost,127.0.0.1,::1,ollama,host.docker.internal",
            ).split(",")
            if item.strip()
        }
        if parsed.hostname.lower() not in allowed:
            raise ModelProviderError(
                "Local-only mode blocked a non-allowlisted model host. "
                "Use a local endpoint or explicitly change the privacy profile."
            )
    return base_url.rstrip("/")


class OpenAICompatibleLocalProvider:
    """Minimal OpenAI-compatible adapter; local-only endpoint policy is fail-closed."""

    def __init__(self) -> None:
        raw_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
        self.local_only = os.getenv("PRIVACY_PROFILE", "local-only").lower() == "local-only"
        self.base_url = validate_model_endpoint(raw_url, self.local_only)
        self.api_key = os.getenv("OLLAMA_API_KEY", "ollama-local")
        self.model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self.timeout = float(os.getenv("MODEL_TIMEOUT_SECONDS", "180"))

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                response.raise_for_status()
                payload = response.json()
            return [item.get("id", "") for item in payload.get("data", []) if item.get("id")]
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelProviderError("Cannot reach configured model endpoint; check its address and service status.") from exc

    async def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=body,
                )
                response.raise_for_status()
                payload = response.json()
            choices = payload.get("choices") or []
            if not choices:
                raise ModelProviderError("Model endpoint returned no choices")
            return choices[0].get("message") or {}
        except httpx.HTTPStatusError as exc:
            raise ModelProviderError(f"Model endpoint returned HTTP {exc.response.status_code}") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelProviderError("Model request failed due to a transport or response-format error.") from exc

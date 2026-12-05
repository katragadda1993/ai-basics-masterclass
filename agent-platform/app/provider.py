import os
from typing import Any

import httpx


class ModelProviderError(RuntimeError):
    pass


class OpenAICompatibleLocalProvider:
    """Minimal OpenAI-compatible adapter; defaults to a local Ollama endpoint."""

    def __init__(self) -> None:
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
        self.api_key = os.getenv("OLLAMA_API_KEY", "ollama-local")
        self.model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self.timeout = float(os.getenv("MODEL_TIMEOUT_SECONDS", "180"))

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                response.raise_for_status()
                payload = response.json()
            return [item.get("id", "") for item in payload.get("data", []) if item.get("id")]
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelProviderError(f"Cannot reach local model endpoint {self.base_url}: {exc}") from exc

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
            async with httpx.AsyncClient(timeout=self.timeout) as client:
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
            detail = exc.response.text[:1000]
            raise ModelProviderError(f"Model endpoint returned HTTP {exc.response.status_code}: {detail}") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelProviderError(f"Model request failed: {exc}") from exc

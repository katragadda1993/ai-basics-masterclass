"""Strictly local Ollama adapter. No cloud fallback and no arbitrary hosts."""
from __future__ import annotations
from dataclasses import dataclass
import json
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import URLError
import ipaddress

class ProviderError(RuntimeError):
    pass

@dataclass(frozen=True)
class ModelInfo:
    name: str
    size_bytes: int | None = None
    modified_at: str | None = None

class OllamaProvider:
    """Minimal Ollama API client restricted to loopback destinations."""
    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout: float = 30,
                 opener=urlopen):
        parsed = urlparse(base_url)
        host = parsed.hostname
        if parsed.scheme != "http" or not host or parsed.username or parsed.password:
            raise ValueError("Ollama endpoint must be an unauthenticated http loopback URL")
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.lower() == "localhost"
        if not loopback or parsed.port != 11434 or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            raise ValueError("Local-only mode permits only localhost on port 11434")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._opener = opener

    def _request(self, path: str, payload: dict | None = None) -> dict:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = Request(self.base_url + path, data=data,
                      headers={"Content-Type": "application/json"} if data else {})
        try:
            with self._opener(req, timeout=self.timeout) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ProviderError("Ollama response exceeded 2 MB limit")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ProviderError("Ollama returned a non-object response")
            return result
        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderError("Ollama is unavailable at the configured local endpoint") from exc
        except json.JSONDecodeError as exc:
            raise ProviderError("Ollama returned invalid JSON") from exc

    def list_models(self) -> list[ModelInfo]:
        payload = self._request("/api/tags")
        models = payload.get("models")
        if not isinstance(models, list):
            raise ProviderError("Ollama model list has an unexpected shape")
        found = []
        for item in models[:200]:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                continue
            size = item.get("size")
            found.append(ModelInfo(item["name"], size if isinstance(size, int) else None,
                                   item.get("modified_at") if isinstance(item.get("modified_at"), str) else None))
        return found

    def chat(self, model: str, prompt: str, system: str | None = None) -> str:
        if not isinstance(model, str) or not model.strip() or len(model) > 200:
            raise ValueError("A valid model name is required")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 50000:
            raise ValueError("Prompt must contain 1–50000 characters")
        messages = []
        if system:
            if len(system) > 8000:
                raise ValueError("System instruction is too long")
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        result = self._request("/api/chat", {"model": model, "messages": messages, "stream": False})
        message = result.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise ProviderError("Ollama response did not contain message content")
        return content

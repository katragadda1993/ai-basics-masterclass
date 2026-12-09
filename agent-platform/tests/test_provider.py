"""Mocked provider tests: no Ollama installation or network required."""
import json
import unittest
from urllib.parse import urlparse

from provider import OllamaProvider, ProviderError


class Response:
    def __init__(self, value):
        self.value = value if isinstance(value, bytes) else json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, limit=-1):
        return self.value[:limit]


class ProviderTests(unittest.TestCase):
    def test_rejects_non_loopback_and_cloud_endpoints(self):
        urls = (
            "https://127.0.0.1:11434",
            "http://example.com:11434",
            "http://127.0.0.1:9999",
            "http://localhost",
            "http://user@localhost:11434",
            "http://localhost:11434/proxy",
            "http://localhost:11434?redirect=https://example.com",
        )
        for url in urls:
            with self.subTest(url=url), self.assertRaises(ValueError):
                OllamaProvider(url)

    def test_lists_models_and_ignores_malformed_entries(self):
        client = OllamaProvider(opener=lambda *a, **k: Response({"models": [
            {"name": "local-model", "size": 123}, {"invalid": True}]}))
        models = client.list_models()
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].name, "local-model")
        self.assertEqual(models[0].size_bytes, 123)

    def test_chat_uses_non_streaming_contract(self):
        captured = {}

        def opener(req, timeout):
            captured["url"] = req.full_url
            captured["payload"] = json.loads(req.data)
            captured["timeout"] = timeout
            return Response({"message": {"content": "A concise answer"}})

        client = OllamaProvider(timeout=7, opener=opener)
        self.assertEqual(client.chat("local-model", "Summarize this", "Be concise"),
                         "A concise answer")
        self.assertEqual(urlparse(captured["url"]).path, "/api/chat")
        self.assertFalse(captured["payload"]["stream"])
        self.assertEqual(captured["payload"]["messages"][0],
                         {"role": "system", "content": "Be concise"})
        self.assertEqual(captured["timeout"], 7)

    def test_malformed_model_response_fails_closed(self):
        client = OllamaProvider(opener=lambda *a, **k: Response({"unexpected": True}))
        with self.assertRaises(ProviderError):
            client.chat("local-model", "Hello")

    def test_invalid_json_fails_closed(self):
        client = OllamaProvider(opener=lambda *a, **k: Response(b"{not-json"))
        with self.assertRaises(ProviderError):
            client.list_models()

    def test_oversized_response_is_rejected(self):
        client = OllamaProvider(opener=lambda *a, **k: Response(b"x" * 2_000_001))
        with self.assertRaises(ProviderError):
            client.list_models()

    def test_prompt_and_model_bounds(self):
        client = OllamaProvider()
        for model, prompt in (("local-model", " "), ("", "Hello"),
                              ("local-model", "x" * 50_001)):
            with self.subTest(model=model, prompt_length=len(prompt)), self.assertRaises(ValueError):
                client.chat(model, prompt)

    def test_system_prompt_bound(self):
        client = OllamaProvider()
        with self.assertRaises(ValueError):
            client.chat("local-model", "Hello", "x" * 8_001)


if __name__ == "__main__":
    unittest.main()

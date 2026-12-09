"""Mocked provider tests: no Ollama installation or network required."""
import json
import unittest
from urllib.parse import urlparse
from provider import OllamaProvider, ProviderError

class Response:
    def __init__(self, value): self.value = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, limit=-1): return self.value[:limit]

class ProviderTests(unittest.TestCase):
    def test_rejects_non_loopback_and_cloud_endpoints(self):
        for url in ("https://127.0.0.1:11434", "http://example.com:11434",
                    "http://127.0.0.1:9999", "http://localhost", "http://user@localhost:11434",\n                    "http://localhost:11434/proxy"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OllamaProvider(url)

    def test_lists_models(self):
        client = OllamaProvider(opener=lambda *a, **k: Response({"models":[
            {"name":"local-model","size":123},{"invalid":True}]}))
        models = client.list_models()
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].name, "local-model")
        self.assertEqual(models[0].size_bytes, 123)

    def test_chat_uses_non_streaming_contract(self):
        captured = {}
        def opener(req, timeout):
            captured["url"] = req.full_url
            captured["payload"] = json.loads(req.data)
            return Response({"message":{"content":"A concise answer"}})
        client = OllamaProvider(opener=opener)
        self.assertEqual(client.chat("local-model", "Summarize this"), "A concise answer")
        self.assertEqual(urlparse(captured["url"]).path, "/api/chat")
        self.assertFalse(captured["payload"]["stream"])
        self.assertEqual(captured["payload"]["messages"][-1]["content"], "Summarize this")

    def test_malformed_model_response_fails_closed(self):
        client = OllamaProvider(opener=lambda *a, **k: Response({"unexpected":True}))
        with self.assertRaises(ProviderError):
            client.chat("local-model", "Hello")

    def test_prompt_bounds(self):
        client = OllamaProvider()
        with self.assertRaises(ValueError):
            client.chat("local-model", " ")

if __name__ == "__main__":
    unittest.main()

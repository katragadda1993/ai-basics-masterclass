import os
import unittest
from unittest.mock import patch

from provider import OllamaProvider, ProviderError, local_base_url


class ProviderTests(unittest.TestCase):
    def test_default_is_loopback(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(local_base_url(), "http://127.0.0.1:11434")

    def test_rejects_remote_endpoint(self):
        with patch.dict(os.environ, {"OLLAMA_BASE_URL": "http://example.com:11434"}):
            with self.assertRaises(ProviderError):
                local_base_url()

    def test_rejects_path_and_query(self):
        for value in ("http://127.0.0.1:11434/api", "http://127.0.0.1:11434/?x=1"):
            with self.subTest(value=value), patch.dict(os.environ, {"OLLAMA_BASE_URL": value}):
                with self.assertRaises(ProviderError):
                    local_base_url()

    def test_rejects_implicit_default_port(self):
        with patch.dict(os.environ, {"OLLAMA_BASE_URL": "http://127.0.0.1"}):
            with self.assertRaises(ProviderError):
                local_base_url()

    def test_prompt_bounds(self):
        with patch.dict(os.environ, {}, clear=True):
            provider = OllamaProvider()
            with self.assertRaises(ProviderError):
                provider.generate("", "model")
            with self.assertRaises(ProviderError):
                provider.generate("x" * 12001, "model")

    def test_model_name_bounds(self):
        with patch.dict(os.environ, {}, clear=True):
            provider = OllamaProvider()
            with self.assertRaises(ProviderError):
                provider.generate("hello", "")


    def test_status_reports_observed_capabilities_without_claiming_tools(self):
        with patch.dict(os.environ, {}, clear=True):
            provider = OllamaProvider()
            with patch.object(provider, "_request", side_effect=[
                {"version": "0.5.7"},
                {"models": [{"name": "example:latest"}]},
            ]):
                status = provider.status()
        self.assertTrue(status["reachable"])
        self.assertEqual(status["model_count"], 1)
        self.assertFalse(status["capabilities"]["native_tool_execution"])
        self.assertEqual(status["capabilities"]["structured_output"], "not_negotiated")

    def test_status_rejects_invalid_version_response(self):
        with patch.dict(os.environ, {}, clear=True):
            provider = OllamaProvider()
            with patch.object(provider, "_request", return_value={}):
                with self.assertRaises(ProviderError):
                    provider.status()

if __name__ == "__main__":
    unittest.main()

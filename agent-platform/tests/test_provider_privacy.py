import unittest

from app.provider import ModelProviderError, validate_model_endpoint


class LocalEndpointPolicyTests(unittest.TestCase):
    def test_loopback_endpoint_allowed(self):
        self.assertEqual(
            validate_model_endpoint("http://127.0.0.1:11434/v1"),
            "http://127.0.0.1:11434/v1",
        )

    def test_compose_service_endpoint_allowed(self):
        self.assertEqual(
            validate_model_endpoint("http://ollama:11434/v1"),
            "http://ollama:11434/v1",
        )

    def test_remote_host_blocked_by_default(self):
        with self.assertRaises(ModelProviderError):
            validate_model_endpoint("https://api.example.com/v1")

    def test_remote_host_allowed_only_when_profile_is_not_local(self):
        self.assertEqual(
            validate_model_endpoint("https://api.example.com/v1", local_only=False),
            "https://api.example.com/v1",
        )

    def test_credentials_in_url_rejected(self):
        with self.assertRaises(ModelProviderError):
            validate_model_endpoint("http://user:secret@localhost:11434/v1")

    def test_non_http_scheme_rejected(self):
        with self.assertRaises(ModelProviderError):
            validate_model_endpoint("file:///tmp/model")

import os
import unittest
from unittest.mock import patch

from app import research


class ResearchSourcePolicyTests(unittest.TestCase):
    def test_requires_https(self):
        with self.assertRaises(ValueError):
            research._validate_url("http://example.com")

    def test_rejects_embedded_credentials(self):
        with self.assertRaises(ValueError):
            research._validate_url("https://user:pass@example.com")

    def test_requires_exact_operator_allowlist(self):
        with patch.dict(os.environ, {"RESEARCH_ALLOWED_HOSTS": "docs.example.org"}):
            with self.assertRaises(ValueError):
                research._validate_url("https://other.example.org/page")

    def test_rejects_nonstandard_port(self):
        with patch.dict(os.environ, {"RESEARCH_ALLOWED_HOSTS": "docs.example.org"}):
            with self.assertRaises(ValueError):
                research._validate_url("https://docs.example.org:8443/page")

    def test_rejects_private_dns_resolution(self):
        with patch.dict(os.environ, {"RESEARCH_ALLOWED_HOSTS": "docs.example.org"}):
            with patch.object(research.socket, "getaddrinfo", return_value=[
                (2, 1, 6, "", ("127.0.0.1", 443))
            ]):
                with self.assertRaises(ValueError):
                    research._validate_url("https://docs.example.org/page")


if __name__ == "__main__":
    unittest.main()

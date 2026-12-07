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


    def test_citation_validator_keeps_only_exactly_fetched_urls(self):
        sources = [{
            "url": "https://docs.example.org/guide",
            "title": "Guide",
            "sha256": "abc123",
        }]
        report = (
            "Supported [guide](https://docs.example.org/guide). "
            "Unsupported [invented](https://evil.example/path)."
        )
        result = research.validate_report_citations(report, sources)
        self.assertIn("[guide](https://docs.example.org/guide)", result)
        self.assertNotIn("[invented](https://evil.example/path)", result)
        self.assertIn("Removed 1 unverified citation link", result)
        self.assertIn("SHA-256: `abc123`", result)

    def test_source_title_is_escaped_as_untrusted_markdown(self):
        source = {"url": "https://docs.example.org/page(test)", "title": "Guide](https://attacker.example)", "sha256": "abc123"}
        result = research.validate_report_citations("Report", [source])
        self.assertNotIn("](https://attacker.example)", result)
        self.assertIn("https://docs.example.org/page%28test%29", result)

    def test_rejects_whitespace_in_url(self):
        with patch.dict(os.environ, {"RESEARCH_ALLOWED_HOSTS": "docs.example.org"}):
            with self.assertRaises(ValueError):
                research._validate_url("https://docs.example.org/a b")

    def test_citation_validator_reports_no_sources(self):
        result = research.validate_report_citations("A claim [fake](https://evil.example)", [])
        self.assertNotIn("[fake](https://evil.example)", result)
        self.assertIn("No external sources were successfully retrieved", result)
        self.assertIn("No source-backed citation could be verified", result)


if __name__ == "__main__":
    unittest.main()

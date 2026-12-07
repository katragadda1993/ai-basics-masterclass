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
        sources = [{"url": "https://docs.example.org/guide", "title": "Guide", "sha256": "abc123"}]
        report = ("Supported [guide](https://docs.example.org/guide). "
                  "Unsupported [invented](https://evil.example/path).")
        result = research.validate_report_citations(report, sources)
        self.assertIn("[guide](https://docs.example.org/guide)", result)
        self.assertNotIn("[invented](https://evil.example/path)", result)
        self.assertIn("Removed 1 unverified citation link", result)
        self.assertIn("SHA-256: `abc123`", result)

    def test_source_title_is_escaped_as_untrusted_markdown(self):
        source = {"url": "https://docs.example.org/page(test)",
                  "title": "Guide](https://attacker.example)", "sha256": "abc123"}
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

    def test_redirect_target_is_revalidated_before_second_request(self):
        class Response:
            status_code = 302
            headers = {"location": "https://untrusted.example/next"}

            def __enter__(self): return self
            def __exit__(self, *args): return False

        class Client:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def stream(self, *args, **kwargs): return Response()

        with patch.object(research, "_validate_url", side_effect=["docs.example.org",
                   ValueError("Research source host is not in RESEARCH_ALLOWED_HOSTS")]) as validate:
            with patch.object(research.httpx, "Client", return_value=Client()):
                with self.assertRaisesRegex(ValueError, "not in RESEARCH_ALLOWED_HOSTS"):
                    research.fetch_research_source("https://docs.example.org/start")
        self.assertEqual(validate.call_count, 2)
        self.assertEqual(validate.call_args_list[1].args[0], "https://untrusted.example/next")

    def test_response_reader_rejects_chunk_that_exceeds_byte_budget(self):
        class Response:
            def iter_bytes(self):
                yield b"a" * 8
                yield b"b" * 5

        with patch.object(research, "MAX_BYTES", 10):
            with self.assertRaisesRegex(ValueError, "response-size limit"):
                research._read_bounded(Response())


if __name__ == "__main__":
    unittest.main()

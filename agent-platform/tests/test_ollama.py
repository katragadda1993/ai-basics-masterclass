"""Network policy tests for the Ollama adapter."""

import pytest

from agent_platform.models.ollama import ProviderError, _validate_loopback_url


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434"],
)
def test_loopback_urls_are_accepted(url: str) -> None:
    assert _validate_loopback_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:11434",
        "http://example.com:11434",
        "http://127.0.0.1:11434/proxy",
        "http://user:password@127.0.0.1:11434",
    ],
)
def test_non_loopback_or_ambiguous_urls_are_rejected(url: str) -> None:
    with pytest.raises(ProviderError):
        _validate_loopback_url(url)

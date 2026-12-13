from __future__ import annotations

import pytest

from agent_platform.models.diagnostics import DiagnosticTrace, FailureCategory, redact


def test_trace_redacts_secret_fields_and_bearer_values() -> None:
    trace = DiagnosticTrace(
        trace_id="t1", task_id="job1", stage="model",
        category=FailureCategory.PROVIDER_PROTOCOL,
        metadata={"api_key": "abc123", "message": "Bearer abc.def and token=xyz"},
    ).to_dict()
    assert trace["metadata"]["api_key"] == "[REDACTED]"
    assert "Bearer [REDACTED]" in trace["metadata"]["message"]
    assert "token=[REDACTED]" in trace["metadata"]["message"]
    assert "abc123" not in str(trace)
    assert "abc.def" not in str(trace)
    assert "xyz" not in str(trace)


@pytest.mark.parametrize(
    "value",
    [
        "token:abc123",
        "TOKEN = abc123",
        "api-key=secret-value",
        "password: p@ssword",
        "Bearer eyJhbGciOiJub25lIn0.signature",
    ],
)
def test_inline_secret_patterns_are_redacted(value: str) -> None:
    result = redact({"message": value})["message"]
    assert "abc123" not in result
    assert "secret-value" not in result
    assert "p@ssword" not in result
    assert "eyJhbGciOiJub25lIn0.signature" not in result
    assert "[REDACTED]" in result


@pytest.mark.parametrize(
    "value",
    [
        "access_token=ghp_exampleSecret123",
        "refresh-token:refreshSecret123",
        "client_secret=clientSecret123",
        "x-api-key:headerSecret123",
        "private_key=pemSecret123",
        "https://example.invalid/callback?access_token=querySecret123&state=ok",
    ],
)
def test_prefixed_and_url_query_credentials_are_redacted(value: str) -> None:
    result = redact({"message": value})["message"]
    for secret in (
        "ghp_exampleSecret123",
        "refreshSecret123",
        "clientSecret123",
        "headerSecret123",
        "pemSecret123",
        "querySecret123",
    ):
        assert secret not in result
    assert "[REDACTED]" in result

def test_redaction_bounds_nested_untrusted_metadata() -> None:
    value = {"items": list(range(150)), "nested": {"password": "hidden"}}
    result = redact(value)
    assert len(result["items"]) == 100
    assert result["nested"]["password"] == "[REDACTED]"


def test_negative_metrics_rejected() -> None:
    trace = DiagnosticTrace(
        trace_id="t", task_id="j", stage="test",
        category=FailureCategory.VALIDATION, duration_ms=-1,
    )
    with pytest.raises(ValueError):
        trace.to_dict()

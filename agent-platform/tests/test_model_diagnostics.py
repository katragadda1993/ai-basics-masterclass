from __future__ import annotations

from typing import Any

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

def test_redaction_uses_one_global_node_budget_for_wide_nested_values() -> None:
    value = {"branch": [{"leaf": "x"} for _ in range(100)] for _ in range(100)}
    result = redact(value)
    rendered = str(result)
    assert "[NODE_LIMIT]" in rendered
    assert len(rendered) < 100_000


def test_non_finite_numbers_are_not_emitted_into_trace_metadata() -> None:
    result = redact({"nan": float("nan"), "positive": float("inf")})
    assert result == {"nan": "[NON_FINITE_NUMBER]", "positive": "[NON_FINITE_NUMBER]"}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("duration_ms", True),
        ("duration_ms", 1.5),
        ("duration_ms", "12"),
        ("input_tokens", False),
        ("input_tokens", 2.5),
        ("input_tokens", "3"),
        ("output_tokens", True),
        ("output_tokens", -1),
    ],
)
def test_metric_fields_reject_non_integer_or_negative_values(
    field: str, value: object
) -> None:
    metrics: dict[str, Any] = {field: value}
    trace = DiagnosticTrace(
        trace_id="t", task_id="j", stage="test",
        category=FailureCategory.VALIDATION,
        **metrics,
    )
    with pytest.raises(ValueError, match=field):
        trace.to_dict()


def test_zero_and_none_metrics_are_valid() -> None:
    trace = DiagnosticTrace(
        trace_id="t", task_id="j", stage="test",
        category=FailureCategory.VALIDATION,
        duration_ms=0, input_tokens=0, output_tokens=None,
    )
    result = trace.to_dict()
    assert result["duration_ms"] == 0
    assert result["input_tokens"] == 0
    assert result["output_tokens"] is None

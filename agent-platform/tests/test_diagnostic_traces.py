import pytest

from agent_platform.diagnostics.traces import DiagnosticTrace, FailureCategory, sanitize_error


def test_trace_serializes_failure_class_and_redacts_credentials():
    trace = DiagnosticTrace(
        trace_id="trace-1", task_id="task-1", stage="model_call", outcome="failed",
        provider_id="local-openai-compatible", model_id="model-x",
        api_protocol="chat_completions",
        failure_category=FailureCategory.PROVIDER_PROTOCOL,
        error_summary="HTTP 401 Bearer abc.def.ghi api_key=sk_test_1234567890",
        latency_ms=42, input_tokens=100, output_tokens=0,
    )
    record = trace.to_record()
    assert record["failure_category"] == "provider_protocol"
    assert "abc.def.ghi" not in record["error_summary"]
    assert "sk_test_1234567890" not in record["error_summary"]


def test_trace_does_not_accept_negative_metrics():
    with pytest.raises(ValueError, match="latency_ms"):
        DiagnosticTrace("t", "task", "execution", "failed", latency_ms=-1)


def test_trace_rejects_boolean_metrics():
    with pytest.raises(ValueError, match="input_tokens"):
        DiagnosticTrace("t", "task", "model", "failed", input_tokens=True)


def test_error_summary_is_bounded_and_url_userinfo_is_redacted():
    result = sanitize_error("failed https://user:password@example.test/path " + "x" * 900)
    assert "user:password" not in result
    assert len(result) == 500


def test_sanitizer_requires_positive_limit():
    with pytest.raises(ValueError):
        sanitize_error("error", limit=0)


@pytest.mark.parametrize(
    "secret",
    [
        "github_pat_" + "a" * 30,
        "AKIAABCDEFGHIJKLMNOP",
        "xoxb-" + "a" * 20,
        "AIza" + "a" * 35,
        "eyJabcdefgh.abcdefgh.abcdefgh",
    ],
)
def test_trace_redacts_additional_credential_formats(secret):
    trace = DiagnosticTrace(
        "trace-secret", "task-secret", "provider_call", "failed",
        error_summary=f"request failed: {secret}",
    )
    assert secret not in trace.to_record()["error_summary"]


def test_trace_redacts_url_query_secrets_and_private_keys():
    private_key = (
        "-----BEGIN PRIVATE KEY-----\\n"
        "sensitive-material\\n"
        "-----END PRIVATE KEY-----"
    )
    trace = DiagnosticTrace(
        "trace-url", "task-url", "provider_call", "failed",
        error_summary=(
            "https://example.test/callback?access_token=secret-value "
            + private_key
        ),
    )
    summary = trace.to_record()["error_summary"]
    assert "secret-value" not in summary
    assert "sensitive-material" not in summary
    assert "[REDACTED]" in summary


@pytest.mark.parametrize(
    "header",
    [
        "Authorization: Basic YWxpY2U6c2VjcmV0",
        "Proxy-Authorization: Basic YWxpY2U6c2VjcmV0",
        "Cookie: sessionid=secret-cookie",
        "Set-Cookie: sessionid=secret-cookie",
        "X-API-Key: secret-header-value",
        "x-goog-api-key: secret-google-value",
    ],
)
def test_trace_redacts_http_auth_and_secret_headers(header):
    trace = DiagnosticTrace(
        "trace-http-secret", "task-http-secret", "http_call", "failed",
        error_summary=f"request failed; {header}",
    )
    summary = trace.to_record()["error_summary"]
    for secret in (
        "YWxpY2U6c2VjcmV0", "secret-cookie",
        "secret-header-value", "secret-google-value",
    ):
        assert secret not in summary
    assert "[REDACTED]" in summary

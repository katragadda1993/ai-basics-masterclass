import json

from agent_platform.diagnostics import (
    DiagnosticTrace, FailureClass, classify_failure, redact,
)


def test_trace_is_json_safe_and_redacts_secret_metadata():
    trace = DiagnosticTrace.create(
        stage="provider.request", outcome="error",
        failure_class=FailureClass.PROVIDER_PROTOCOL,
        metadata={
            "endpoint": "http://localhost:11434",
            "authorization": "Bearer super-secret",
            "detail": "Bearer abc.def api_key=xyz",
            "nested": {"client_secret": "hidden"},
        },
    )
    encoded = json.dumps(trace.to_dict())
    for secret in ("super-secret", "abc.def", "xyz", "hidden"):
        assert secret not in encoded
    assert "[REDACTED]" in encoded


def test_classifier_uses_stable_identifiers_not_error_text():
    assert classify_failure("provider.chat_completions", "invalid_delta") is FailureClass.PROVIDER_PROTOCOL
    assert classify_failure("retrieval.symbol_lookup") is FailureClass.RETRIEVAL
    assert classify_failure("execution.subprocess") is FailureClass.EXECUTION
    assert classify_failure("validation.tests", "test_failure") is FailureClass.VALIDATION
    assert classify_failure("somewhere", "mysterious") is FailureClass.UNKNOWN


def test_redaction_bounds_depth_and_list_size():
    value = {"items": list(range(150)), "deep": {"a": {"b": {"c": {"d": 1}}}}}
    result = redact(value)
    assert len(result["items"]) == 100


def test_redacts_opaque_credentials_and_url_userinfo():
    value = {
        "endpoint": "https://alice:password123@example.invalid/api",
        "description": "token ghp_" + "A" * 36,
        "other": "github_pat_" + "B" * 30,
        "cloud": "AKIA1234567890ABCDEF",
        "provider": "sk-" + "C" * 32,
        "jwt": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signaturelongenough",
    }
    encoded = json.dumps(redact(value))
    for secret in ("alice", "password123", "ghp_", "github_pat_", "AKIA1234567890ABCDEF", "sk-", "eyJhbGci"):
        assert secret not in encoded
    assert "[REDACTED]@example.invalid" in encoded


def test_redacts_query_credentials_and_additional_provider_tokens():
    value = {
        "url": "https://example.invalid/callback?access_token=query-secret&state=ok",
        "message": "xoxb-" + "D" * 20 + " npm_" + "E" * 24 + " AIza" + "F" * 35,
    }
    encoded = json.dumps(redact(value))
    for secret in ("query-secret", "xoxb-", "npm_", "AIza"):
        assert secret not in encoded
    assert "state=ok" in encoded


def test_redacts_private_key_material():
    value = "before -----BEGIN PRIVATE KEY-----\nprivate-material\n-----END PRIVATE KEY----- after"
    result = redact(value)
    assert "private-material" not in result
    assert "[REDACTED PRIVATE KEY]" in result

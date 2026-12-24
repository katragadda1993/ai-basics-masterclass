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


def test_redacts_credentials_from_all_trace_fields_not_only_metadata():
    trace = DiagnosticTrace.create(
        stage="request https://alice:password123@example.invalid/path",
        outcome="failed api_key=stage-secret",
        provider_id="https://user:provider-secret@example.invalid",
        model_id="model token=identifier-secret",
        metadata={"safe": "value"},
    )
    encoded = json.dumps(trace.to_dict())
    for secret in (
        "alice", "password123", "stage-secret", "user", "provider-secret",
        "identifier-secret",
    ):
        assert secret not in encoded
    assert "example.invalid" in encoded


def test_redacts_private_key_material():
    value = "before -----BEGIN PRIVATE KEY-----\nprivate-material\n-----END PRIVATE KEY----- after"
    result = redact(value)
    assert "private-material" not in result
    assert "[REDACTED PRIVATE KEY]" in result


def test_provider_protocol_error_is_not_misclassified_as_model_reasoning():
    # Stage names often include "model"; the stable protocol error must win.
    assert classify_failure("model_gateway", "tool_call_id_missing") is FailureClass.PROVIDER_PROTOCOL
    assert classify_failure("model_gateway", "tool_result_mismatch") is FailureClass.PROVIDER_PROTOCOL
    assert classify_failure("model_gateway", "stream_assembly_error") is FailureClass.PROVIDER_PROTOCOL


def test_specific_tool_schema_and_context_errors_override_generic_stage():
    assert classify_failure("model_gateway", "tool_arguments_invalid") is FailureClass.TOOL_SCHEMA
    assert classify_failure("model_gateway", "context_length_exceeded") is FailureClass.CONTEXT_TRUNCATION
    assert classify_failure("model_gateway", "model_refusal") is FailureClass.MODEL_REASONING


def test_redaction_produces_strict_json_for_non_finite_numbers():
    value = {
        "nan": float("nan"),
        "positive_infinity": float("inf"),
        "negative_infinity": float("-inf"),
        "finite": 1.25,
    }
    safe = redact(value)
    encoded = json.dumps(safe, allow_nan=False)
    assert "[non-finite-number]" in encoded
    assert safe["finite"] == 1.25



def test_trace_preserves_token_usage_metrics_while_redacting_credentials():
    trace = DiagnosticTrace.create(
        stage="provider.chat",
        outcome="ok",
        input_tokens=1234,
        output_tokens=567,
        metadata={
            "total_tokens": 1801,
            "cached_tokens": 200,
            "access_token": "must-not-leak",
            "api_token": "also-secret",
        },
    )
    result = trace.to_dict()
    assert result["input_tokens"] == 1234
    assert result["output_tokens"] == 567
    assert result["metadata"]["total_tokens"] == 1801
    assert result["metadata"]["cached_tokens"] == 200
    assert result["metadata"]["access_token"] == "[REDACTED]"
    assert result["metadata"]["api_token"] == "[REDACTED]"

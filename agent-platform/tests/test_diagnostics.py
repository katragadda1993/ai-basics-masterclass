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
    assert "super-secret" not in encoded
    assert "abc.def" not in encoded
    assert "xyz" not in encoded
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

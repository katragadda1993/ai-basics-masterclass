from dataclasses import FrozenInstanceError

import pytest

from agent_platform.failure_diagnostics import (
    FailureCategory, create_diagnostic_trace,
)


def make(**overrides):
    values = dict(
        task_id="task-123",
        category=FailureCategory.PROVIDER_PROTOCOL,
        error_code="provider.invalid_tool_call",
        message="Invalid tool-call response",
        metadata={"provider_id": "local", "model_id": "model-a", "attempt": 2},
        timestamp_ms=1234,
    )
    values.update(overrides)
    return create_diagnostic_trace(**values)


def test_trace_has_stable_shape_and_unique_id():
    first, second = make(), make()
    assert first.trace_id != second.trace_id
    assert first.to_dict()["category"] == "provider_protocol"
    assert first.task_id == "task-123"


def test_secret_values_are_redacted_from_message_and_metadata():
    trace = make(
        message="Authorization: Bearer super-secret-value",
        metadata={"provider_id": "Authorization: Bearer another-secret"},
    )
    rendered = repr(trace.to_dict())
    assert "super-secret-value" not in rendered
    assert "another-secret" not in rendered
    assert "[REDACTED]" in rendered
    token_trace = make(message="credential sk-1234567890abcdef")
    assert "sk-1234567890abcdef" not in token_trace.message


def test_unknown_and_sensitive_metadata_fields_are_dropped():
    trace = make(metadata={
        "provider_id": "local",
        "prompt": "private user content",
        "tool_arguments": "private arguments",
        "response_body": "private response",
        "api_key": "secret",
    })
    assert trace.metadata == {"provider_id": "local"}


def test_metadata_is_bounded_and_values_are_scalar_only():
    trace = make(metadata={
        "attempt": 10**30,
        "duration_ms": 42,
        "retryable": True,
        "stage": ["not", "allowed"],
    })
    assert trace.metadata == {
        "attempt": 1_000_000_000,
        "duration_ms": 42,
        "retryable": True,
    }


@pytest.mark.parametrize("bad", ["", "UPPER", "has spaces", "x" * 97])
def test_error_code_must_be_stable_identifier(bad):
    with pytest.raises(ValueError, match="error_code"):
        make(error_code=bad)


@pytest.mark.parametrize("bad", [True, -1, 1.5, "1"])
def test_timestamp_must_be_nonnegative_integer(bad):
    with pytest.raises(ValueError, match="timestamp_ms"):
        make(timestamp_ms=bad)


def test_category_must_be_enum_not_untrusted_string():
    with pytest.raises(ValueError, match="FailureCategory"):
        make(category="execution")


def test_message_is_bounded_and_redacted():
    trace = make(message="api_key=hidden-secret " + "x" * 900)
    assert len(trace.message) <= 512
    assert "hidden-secret" not in trace.message


def test_trace_is_immutable():
    trace = make()
    with pytest.raises((FrozenInstanceError, AttributeError)):
        trace.task_id = "changed"


def test_all_failure_classes_are_available():
    assert {item.value for item in FailureCategory} == {
        "model_reasoning", "provider_protocol", "context_truncation",
        "retrieval", "tool_schema", "orchestration_state", "execution",
        "validation",
    }

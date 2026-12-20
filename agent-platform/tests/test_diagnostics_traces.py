import pytest

from agent_platform.diagnostics.traces import DiagnosticTrace, FailureCategory


def make_trace(**overrides):
    values = {
        "trace_id": "trace-1",
        "task_id": "task-1",
        "stage": "provider.request",
        "outcome": "error",
    }
    values.update(overrides)
    return DiagnosticTrace(**values)


def test_trace_redacts_credentials_from_every_free_form_field():
    trace = make_trace(
        stage="request https://alice:password123@example.invalid/path",
        outcome="failed api_key=stage-secret",
        provider_id="https://user:provider-secret@example.invalid",
        model_id="model token=identifier-secret",
        api_protocol="Bearer protocol-secret",
        prompt_version="client_secret=prompt-secret",
        config_version="https://user:config-secret@example.invalid",
        error_summary="request failed",
    )
    record = trace.to_record()
    serialized = repr(record)
    for secret in (
        "alice", "password123", "stage-secret", "user", "provider-secret",
        "identifier-secret", "protocol-secret", "prompt-secret", "config-secret",
    ):
        assert secret not in serialized
    assert record["failure_category"] is None


def test_trace_preserves_safe_metadata_and_failure_category():
    trace = make_trace(
        provider_id="ollama-local",
        model_id="qwen-coder",
        failure_category=FailureCategory.PROVIDER_PROTOCOL,
        latency_ms=42,
        input_tokens=100,
    )
    record = trace.to_record()
    assert record["provider_id"] == "ollama-local"
    assert record["model_id"] == "qwen-coder"
    assert record["failure_category"] == "provider_protocol"
    assert record["latency_ms"] == 42


@pytest.mark.parametrize("field,value", [
    ("provider_id", 42),
    ("model_id", "m" * 257),
    ("api_protocol", []),
    ("prompt_version", "p" * 257),
    ("config_version", 1),
    ("failure_category", "provider_protocol"),
    ("cache_hit", "yes"),
    ("error_summary", {"unexpected": "object"}),
    ("error_code", 7),
])
def test_trace_rejects_invalid_optional_metadata(field, value):
    with pytest.raises(ValueError):
        make_trace(**{field: value})

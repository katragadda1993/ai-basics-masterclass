"""Capability probe contract and diagnostics regression tests."""
import pytest

from agent_platform.models.capabilities import Capability, ollama_profile, unknown
from agent_platform.models.diagnostics import DiagnosticTrace, FailureCategory, redact


def test_unknown_profile_is_conservative_and_serializable() -> None:
    profile = unknown("gateway", "vendor/model-v1", "openai-compatible")
    payload = profile.to_dict()
    assert payload["tool_calling"] == {"supported": None, "evidence": "unknown", "detail": "Not probed"}
    assert payload["context_length"] is None
    assert payload["provider"] == "gateway"


def test_ollama_profile_distinguishes_declared_from_unknown() -> None:
    profile = ollama_profile(
        "local-model",
        {
            "capabilities": ["completion", "tools"],
            "model_info": {"model.context_length": 32768},
        },
    )
    assert profile.tool_calling == Capability(
        True, "declared", "Reported by Ollama model metadata; runtime contract test still required"
    )
    assert profile.context_length == 32768
    assert profile.parallel_tool_calls.supported is None
    assert profile.streaming.supported is None
    assert profile.responses_api.supported is False


@pytest.mark.parametrize("payload", [None, [], "bad", {"capabilities": "tools"}, {"model_info": []}])
def test_ollama_profile_rejects_malformed_metadata(payload: object) -> None:
    with pytest.raises(ValueError):
        ollama_profile("local-model", payload)


@pytest.mark.parametrize(
    "value",
    [True, False, 0, -1, 1.5],
)
def test_context_length_metadata_requires_positive_non_boolean_integer(value: object) -> None:
    profile = ollama_profile("local-model", {"capabilities": [], "model_info": {"x.context_length": value}})
    assert profile.context_length is None


def test_diagnostic_trace_redacts_secrets_and_bounds_metadata() -> None:
    trace = DiagnosticTrace(
        trace_id="trace-1",
        task_id="task-1",
        stage="provider",
        category=FailureCategory.PROVIDER_PROTOCOL,
        metadata={
            "authorization": "Bearer top-secret",
            "nested": {"api_key": "do-not-leak", "message": "token=abc123"},
        },
    ).to_dict()
    rendered = repr(trace)
    assert "top-secret" not in rendered
    assert "do-not-leak" not in rendered
    assert "abc123" not in rendered
    assert trace["metadata"]["authorization"] == "[REDACTED]"


@pytest.mark.parametrize("metric", [True, False, -1, 1.2])
def test_diagnostic_metrics_reject_bool_negative_and_fractional_values(metric: object) -> None:
    trace = DiagnosticTrace(
        trace_id="trace-1",
        task_id="task-1",
        stage="validation",
        category=FailureCategory.VALIDATION,
        input_tokens=metric,  # type: ignore[arg-type]
    )
    with pytest.raises(ValueError):
        trace.to_dict()


def test_redactor_does_not_emit_non_finite_numbers() -> None:
    result = redact({"latency": float("inf")})
    assert result == {"latency": "[NON_FINITE_NUMBER]"}


@pytest.mark.parametrize(
    "secret",
    [
        "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
        "github_pat_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
        "glpat-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
        "AKIA1234567890ABCDEF",
        "xoxb-12345678901234567890-abcdef",
        "sk-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
        "-----BEGIN PRIVATE KEY-----\\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\\n-----END PRIVATE KEY-----",
    ],
)
def test_diagnostic_redactor_masks_common_inline_credential_formats(secret: str) -> None:
    rendered = repr(redact({"message": f"provider error: {secret}"}))
    assert secret not in rendered
    assert "[REDACTED" in rendered


def test_diagnostic_redactor_keeps_short_non_secret_identifiers() -> None:
    assert redact({"message": "status=sk-short"}) == {"message": "status=sk-short"}

def test_diagnostic_redactor_masks_multiline_pem_in_generic_message() -> None:
    pem = "-----BEGIN PRIVATE KEY-----\nprivate-material\n-----END PRIVATE KEY-----"
    rendered = repr(redact({"message": f"failed to parse {pem}"}))
    assert "private-material" not in rendered
    assert "[REDACTED_PRIVATE_KEY]" in rendered


def test_diagnostic_redactor_masks_inline_credentials_in_nested_lists() -> None:
    rendered = redact({"events": [{"message": "request failed ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"}]})
    assert "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456" not in repr(rendered)
    assert "[REDACTED_CREDENTIAL]" in repr(rendered)

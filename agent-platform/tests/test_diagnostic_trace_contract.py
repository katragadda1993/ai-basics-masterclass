from __future__ import annotations

from uuid import uuid4

import pytest

from agent_platform.models.traces import DiagnosticTrace, FailureCategory


@pytest.mark.parametrize(
    "category",
    [
        "model_reasoning",
        "provider_protocol",
        "context_truncation",
        "retrieval",
        "tool_schema",
        "orchestration_state",
        "execution",
        "execution_safety",
        "validation",
    ],
)
def test_failure_taxonomy_accepts_stable_categories(category: str) -> None:
    trace = DiagnosticTrace(
        trace_id=str(uuid4()),
        task_id=str(uuid4()),
        stage="validation",
        status="error",
        elapsed_ms=1,
        failure_category=category,  # type: ignore[arg-type]
    )
    assert trace.to_dict()["failure_category"] == category


def test_trace_contract_never_accepts_unstructured_payload_fields() -> None:
    trace = DiagnosticTrace(
        trace_id=str(uuid4()),
        task_id=str(uuid4()),
        stage="provider_request",
        status="error",
        elapsed_ms=5,
        provider="local",
        model_id="mock-model",
        safe_code="invalid_response_shape",
    )
    payload = trace.to_dict()
    assert "prompt" not in payload
    assert "arguments" not in payload
    assert "headers" not in payload
    assert "response_body" not in payload
    assert "safe_code" in payload


@pytest.mark.parametrize("label", ["bad\nlabel", "x" * 201])
def test_trace_rejects_unbounded_or_control_character_labels(label: str) -> None:
    with pytest.raises(ValueError):
        DiagnosticTrace(
            trace_id=str(uuid4()),
            task_id=str(uuid4()),
            stage="provider",
            status="error",
            elapsed_ms=0,
            safe_code=label,
        )

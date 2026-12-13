from __future__ import annotations

from uuid import uuid4

import pytest

from agent_platform.models.traces import DiagnosticTrace


def test_trace_serializes_allowlisted_metadata_only() -> None:
    trace = DiagnosticTrace(
        trace_id=str(uuid4()), task_id=str(uuid4()), stage="model_request",
        status="error", elapsed_ms=120, provider="local", model_id="example",
        failure_category="provider_protocol", safe_code="invalid_tool_arguments",
    )
    payload = trace.to_dict()
    assert payload["failure_category"] == "provider_protocol"
    assert "prompt" not in payload and "headers" not in payload
    assert "arguments" not in payload and "response_body" not in payload


def test_trace_rejects_invalid_ids_and_negative_counters() -> None:
    with pytest.raises(ValueError):
        DiagnosticTrace(trace_id="bad", task_id=str(uuid4()), stage="x",
                        status="ok", elapsed_ms=1)
    with pytest.raises(ValueError):
        DiagnosticTrace(trace_id=str(uuid4()), task_id=str(uuid4()), stage="x",
                        status="ok", elapsed_ms=1, input_tokens=-1)

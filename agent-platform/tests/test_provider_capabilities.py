from dataclasses import FrozenInstanceError

import pytest

from agent_platform.provider_capabilities import (
    CapabilityProfile, Support, profile_from_probe,
)


def test_probe_is_explicit_and_missing_features_remain_unknown():
    profile = profile_from_probe(
        provider_id="local", model_id="model-x", api_protocol="chat-completions",
        evidence={"tool_calling": True, "parallel_tool_calls": False},
    )
    assert profile.features["tool_calling"] is Support.SUPPORTED
    assert profile.features["parallel_tool_calls"] is Support.UNSUPPORTED
    assert profile.features["streaming"] is Support.UNKNOWN


def test_profile_fingerprint_is_stable_and_feature_sensitive():
    args = dict(provider_id="p", model_id="m", api_protocol="chat",
                evidence={"tool_calling": True})
    first = profile_from_probe(**args)
    assert first.fingerprint() == profile_from_probe(**args).fingerprint()
    assert first.fingerprint() != profile_from_probe(
        **{**args, "evidence": {"tool_calling": False}}
    ).fingerprint()


@pytest.mark.parametrize("limit", [0, -1])
def test_invalid_limits_rejected(limit):
    with pytest.raises(ValueError):
        CapabilityProfile("p", "m", "chat", {}, context_limit=limit)


def test_unknown_feature_rejected():
    with pytest.raises(ValueError, match="unknown capability"):
        CapabilityProfile("p", "m", "chat", {"invented": Support.SUPPORTED})


def test_profile_is_immutable():
    profile = profile_from_probe(
        provider_id="p", model_id="m", api_protocol="chat", evidence={}
    )
    with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
        profile.provider_id = "other"


def test_nested_feature_mapping_is_immutable_and_fingerprint_stable():
    features = {"tool_calling": Support.SUPPORTED}
    profile = CapabilityProfile("p", "m", "chat", features)
    before = profile.fingerprint()
    features["tool_calling"] = Support.UNSUPPORTED
    assert profile.features["tool_calling"] is Support.SUPPORTED
    with pytest.raises(TypeError):
        profile.features["tool_calling"] = Support.UNSUPPORTED
    assert profile.fingerprint() == before


@pytest.mark.parametrize("ambiguous", [1, 0, "true", "false", None, [], {}])
def test_probe_does_not_coerce_ambiguous_evidence(ambiguous):
    profile = profile_from_probe(
        provider_id="p", model_id="m", api_protocol="chat",
        evidence={"tool_calling": ambiguous},
    )
    assert profile.features["tool_calling"] is Support.UNKNOWN


@pytest.mark.parametrize("limit", [True, False, "1024"])
def test_non_integer_or_boolean_limits_rejected(limit):
    with pytest.raises(ValueError):
        CapabilityProfile("p", "m", "chat", {}, context_limit=limit)


def test_protocol_identifier_is_validated():
    with pytest.raises(ValueError, match="api_protocol"):
        CapabilityProfile("p", "m", " ", {})


def test_streaming_tool_delta_capability_is_independent():
    profile = profile_from_probe(
        provider_id="p", model_id="m", api_protocol="chat",
        evidence={"streaming": True, "streaming_tool_deltas": False},
    )
    assert profile.features["streaming"] is Support.SUPPORTED
    assert profile.features["streaming_tool_deltas"] is Support.UNSUPPORTED



def test_probe_diagnostic_record_redacts_secrets_in_all_free_form_fields():
    from agent_platform.diagnostics.traces import DiagnosticTrace

    trace = DiagnosticTrace(
        trace_id="trace-safe",
        task_id="task-safe",
        stage="model_call",
        outcome="failed",
        provider_id="https://user:password@example.test",
        model_id="model?access_token=private-value",
        api_protocol="chat_completions",
        error_code="api_key=secret-value",
        error_summary="request failed",
    )
    record = trace.to_record()
    serialized = str(record)
    for secret in ("password", "private-value", "secret-value"):
        assert secret not in serialized
    assert "[REDACTED]" in serialized


@pytest.mark.parametrize("evidence", [
    {"tool_callng": True},
    {"invented_feature": False},
    {1: True},
])
def test_probe_rejects_unknown_or_invalid_evidence_keys(evidence):
    with pytest.raises(ValueError, match="unknown or invalid"):
        profile_from_probe(
            provider_id="p", model_id="m", api_protocol="chat",
            evidence=evidence,
        )


@pytest.mark.parametrize("evidence", [None, [], "tool_calling"])
def test_probe_rejects_non_mapping_evidence(evidence):
    with pytest.raises(ValueError, match="evidence must be a mapping"):
        profile_from_probe(
            provider_id="p", model_id="m", api_protocol="chat",
            evidence=evidence,
        )

def test_evidence_id_is_scoped_to_provider_model_and_limits():
    base = dict(api_protocol="chat", evidence={"tool_calling": True})
    first = profile_from_probe(provider_id="local", model_id="model-a", **base)
    other_model = profile_from_probe(provider_id="local", model_id="model-b", **base)
    other_provider = profile_from_probe(provider_id="remote", model_id="model-a", **base)
    other_limit = profile_from_probe(
        provider_id="local", model_id="model-a", context_limit=8192, **base
    )
    assert len({first.evidence_id, other_model.evidence_id,
                other_provider.evidence_id, other_limit.evidence_id}) == 4
    assert first.evidence_id == profile_from_probe(
        provider_id="local", model_id="model-a", **base
    ).evidence_id

"""Deterministic, provider-neutral model capability profiles.

This module deliberately records observed capabilities separately from configured
intent. A successful HTTP connection is not evidence that a model supports tools,
streaming, structured output, or cancellation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from hashlib import sha256
import json
from typing import Any, Mapping


class FailureClass(StrEnum):
    MODEL_REASONING = "model_reasoning"
    PROVIDER_PROTOCOL = "provider_protocol"
    CONTEXT_TRUNCATION = "context_truncation"
    RETRIEVAL = "retrieval"
    TOOL_SCHEMA = "tool_schema"
    ORCHESTRATION_STATE = "orchestration_state"
    EXECUTION = "execution"
    VALIDATION = "validation"


@dataclass(frozen=True, slots=True)
class CapabilityProfile:
    provider_id: str
    model_id: str
    protocol: str
    chat_completions: bool = False
    responses_api: bool = False
    tool_calling: bool = False
    parallel_tool_calls: bool = False
    structured_outputs: bool = False
    streaming: bool = False
    reasoning_effort: bool = False
    cancellation: bool = False
    token_accounting: bool = False
    context_limit: int | None = None
    output_limit: int | None = None
    observed_at: str | None = None
    probe_version: int = 1

    def __post_init__(self) -> None:
        if not self.provider_id.strip() or not self.model_id.strip():
            raise ValueError("provider_id and model_id are required")
        if self.context_limit is not None and self.context_limit <= 0:
            raise ValueError("context_limit must be positive")
        if self.output_limit is not None and self.output_limit <= 0:
            raise ValueError("output_limit must be positive")
        if self.parallel_tool_calls and not self.tool_calling:
            raise ValueError("parallel_tool_calls requires tool_calling")

    def canonical(self) -> dict[str, Any]:
        return asdict(self)

    def fingerprint(self) -> str:
        payload = json.dumps(self.canonical(), sort_keys=True, separators=(",", ":"))
        return sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class FeatureDecision:
    enabled: bool
    reason: str


def feature_decision(profile: CapabilityProfile, feature: str) -> FeatureDecision:
    """Fail closed for unknown or unprobed features; never infer support."""
    if feature not in {
        "tool_calling", "parallel_tool_calls", "structured_outputs", "streaming",
        "reasoning_effort", "cancellation", "token_accounting",
        "chat_completions", "responses_api",
    }:
        return FeatureDecision(False, "unknown feature; disabled by default")
    supported = bool(getattr(profile, feature))
    return FeatureDecision(
        supported,
        "explicitly observed in capability profile" if supported
        else "not observed; use the non-feature fallback",
    )


def sanitize_probe_error(error: BaseException) -> str:
    """Return a bounded diagnostic without URLs, headers, or credential values."""
    text = str(error)
    # Do not include exception messages: SDKs frequently embed request headers.
    return f"{type(error).__name__}: probe failed (details redacted)"


def classify_failure(stage: str, evidence: Mapping[str, Any] | None = None) -> FailureClass:
    """Map a known failing stage to a stable diagnostic category."""
    del evidence  # Evidence is retained by the caller, never interpreted as instructions.
    mapping = {
        "model": FailureClass.MODEL_REASONING,
        "protocol": FailureClass.PROVIDER_PROTOCOL,
        "context": FailureClass.CONTEXT_TRUNCATION,
        "retrieval": FailureClass.RETRIEVAL,
        "schema": FailureClass.TOOL_SCHEMA,
        "orchestration": FailureClass.ORCHESTRATION_STATE,
        "execution": FailureClass.EXECUTION,
        "validation": FailureClass.VALIDATION,
    }
    try:
        return mapping[stage]
    except KeyError as exc:
        raise ValueError(f"unknown failure stage: {stage}") from exc

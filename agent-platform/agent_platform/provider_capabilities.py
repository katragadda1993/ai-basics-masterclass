"""Deterministic, provider-neutral capability records and probe normalization.

A successful HTTP response is not evidence that a model supports a feature.
Adapters must supply explicit probe evidence; unknown remains unknown.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
import json
from types import MappingProxyType
from typing import Mapping


class Support(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


_FEATURES = (
    "chat_completions", "responses_api", "tool_calling", "parallel_tool_calls",
    "structured_outputs", "streaming", "streaming_tool_deltas", "cancellation", "token_accounting",
    "reasoning_controls",
)

# Public immutable feature vocabulary shared by probe adapters and profile validation.
SUPPORTED_FEATURES = frozenset(_FEATURES)


@dataclass(frozen=True, slots=True)
class CapabilityProfile:
    provider_id: str
    model_id: str
    api_protocol: str
    features: Mapping[str, Support]
    context_limit: int | None = None
    output_limit: int | None = None
    evidence_id: str = "unprobed"

    def __post_init__(self) -> None:
        for field in ("provider_id", "model_id", "api_protocol"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip() or len(value) > 128:
                raise ValueError(f"{field} must be a non-empty string of at most 128 chars")
        for field in ("context_limit", "output_limit"):
            value = getattr(self, field)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value <= 0
            ):
                raise ValueError(f"{field} must be a positive integer or None")
        if (
            self.context_limit is not None
            and self.output_limit is not None
            and self.output_limit > self.context_limit
        ):
            raise ValueError("output_limit cannot exceed context_limit")
        unknown = set(self.features) - set(_FEATURES)
        if unknown:
            raise ValueError(f"unknown capability keys: {', '.join(sorted(unknown))}")
        normalized = {key: Support(value) for key, value in self.features.items()}
        object.__setattr__(self, "features", MappingProxyType(normalized))

    def canonical(self) -> dict[str, object]:
        return {
            "provider_id": self.provider_id,
            "model_id": self.model_id,
            "api_protocol": self.api_protocol,
            "features": {
                key: value.value for key, value in sorted(self.features.items())
            },
            "context_limit": self.context_limit,
            "output_limit": self.output_limit,
            "evidence_id": self.evidence_id,
        }

    def fingerprint(self) -> str:
        payload = json.dumps(self.canonical(), sort_keys=True, separators=(",", ":"))
        return sha256(payload.encode()).hexdigest()


def profile_from_probe(
    *,
    provider_id: str, model_id: str, api_protocol: str,
    evidence: Mapping[str, object], context_limit: int | None = None,
    output_limit: int | None = None,
) -> CapabilityProfile:
    """Normalize adapter evidence. Missing, malformed or ambiguous values stay unknown."""
    if not isinstance(evidence, Mapping):
        raise ValueError("evidence must be a mapping of known feature names")

    # A misspelled feature must not silently disappear from the profile. A
    # profile containing UNKNOWN for the intended feature could otherwise be
    # mistaken for a complete probe run by callers that only inspect the
    # returned record. Reject malformed adapter contracts before normalization.
    invalid_names = [
        name for name in evidence
        if not isinstance(name, str) or name not in _FEATURES
    ]
    if invalid_names:
        raise ValueError("unknown or invalid capability evidence names")

    features: dict[str, Support] = {}
    for name in _FEATURES:
        value = evidence.get(name)
        if value is True:
            features[name] = Support.SUPPORTED
        elif value is False:
            features[name] = Support.UNSUPPORTED
        else:
            features[name] = Support.UNKNOWN

    # Evidence identity must be scoped to the exact provider/model and declared
    # limits. Otherwise two models with identical booleans share an evidence ID,
    # which can mislead persistence and diagnostics even though profile
    # fingerprints differ. Do not include endpoint credentials or free-form
    # provider metadata in this digest.
    safe_evidence = {
        "provider_id": provider_id,
        "model_id": model_id,
        "protocol": api_protocol,
        "context_limit": context_limit,
        "output_limit": output_limit,
        "features": {k: v.value for k, v in sorted(features.items())},
    }
    evidence_id = sha256(
        json.dumps(safe_evidence, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return CapabilityProfile(
        provider_id=provider_id, model_id=model_id, api_protocol=api_protocol,
        features=features, context_limit=context_limit, output_limit=output_limit,
        evidence_id=evidence_id,
    )

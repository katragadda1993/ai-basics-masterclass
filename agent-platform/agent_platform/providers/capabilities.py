"""Provider-neutral, evidence-based model capability profiles.

A capability is never inferred from a provider brand or an OpenAI-compatible URL.
Unknown remains unknown until a user-run probe or contract test supplies evidence.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Mapping


class Support(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


CAPABILITY_NAMES = (
    "chat_completions", "responses_api", "tool_calling", "parallel_tool_calls",
    "structured_outputs", "streaming", "streaming_tool_deltas", "cancellation",
    "reasoning_controls", "token_accounting",
)


@dataclass(frozen=True, slots=True)
class CapabilityProfile:
    provider_id: str
    model_id: str
    api_protocol: str
    capabilities: Mapping[str, Support]
    context_window: int | None = None
    max_output_tokens: int | None = None
    evidence_id: str | None = None
    profile_version: int = 1

    def __post_init__(self) -> None:
        for field in ("provider_id", "model_id", "api_protocol"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip() or len(value) > 128:
                raise ValueError(f"{field} must be a non-empty string of at most 128 chars")
        if self.profile_version != 1:
            raise ValueError("unsupported capability profile version")
        for field in ("context_window", "max_output_tokens"):
            value = getattr(self, field)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value <= 0):
                raise ValueError(f"{field} must be a positive integer or None")
        unknown = set(self.capabilities) - set(CAPABILITY_NAMES)
        if unknown:
            raise ValueError(f"unknown capabilities: {', '.join(sorted(unknown))}")
        normalized = {}
        for name in CAPABILITY_NAMES:
            value = self.capabilities.get(name, Support.UNKNOWN)
            try:
                normalized[name] = Support(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid support value for {name}") from exc
        object.__setattr__(self, "capabilities", normalized)

    def supports(self, name: str) -> bool | None:
        if name not in CAPABILITY_NAMES:
            raise KeyError(name)
        value = self.capabilities[name]
        return True if value is Support.SUPPORTED else False if value is Support.UNSUPPORTED else None

    def to_record(self) -> dict[str, object]:
        record = asdict(self)
        record["capabilities"] = {k: v.value for k, v in self.capabilities.items()}
        return record

    def fingerprint(self) -> str:
        payload = json.dumps(self.to_record(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def merge_probe_results(
    *, provider_id: str, model_id: str, api_protocol: str,
    results: Mapping[str, Support | str], context_window: int | None = None,
    max_output_tokens: int | None = None, evidence_id: str | None = None,
) -> CapabilityProfile:
    """Build a profile from explicit probe outcomes; absent probes stay unknown."""
    return CapabilityProfile(
        provider_id=provider_id, model_id=model_id, api_protocol=api_protocol,
        capabilities=results, context_window=context_window,
        max_output_tokens=max_output_tokens, evidence_id=evidence_id,
    )

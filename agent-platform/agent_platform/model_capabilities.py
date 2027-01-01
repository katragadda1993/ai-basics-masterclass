"""Deterministic, evidence-backed model/provider capability profiles.

A capability is never inferred from a provider brand or OpenAI-compatible URL.
Unknown remains unknown until an explicit contract probe succeeds. Probes are
caller-supplied so this module never sends repository data or credentials itself.
"""
from __future__ import annotations

import asyncio
import math
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Awaitable, Callable, Mapping


class Support(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


class Capability(StrEnum):
    CHAT_COMPLETIONS = "chat_completions"
    RESPONSES_API = "responses_api"
    TOOL_CALLING = "tool_calling"
    PARALLEL_TOOL_CALLS = "parallel_tool_calls"
    STRUCTURED_OUTPUTS = "structured_outputs"
    STREAMING = "streaming"
    STREAMING_TOOL_DELTAS = "streaming_tool_deltas"
    REASONING_CONTROLS = "reasoning_controls"
    CANCELLATION = "cancellation"
    TOKEN_ACCOUNTING = "token_accounting"
    ERROR_MAPPING = "error_mapping"


@dataclass(frozen=True, slots=True)
class CapabilityEvidence:
    support: Support
    method: str
    detail: str = ""

    def __post_init__(self) -> None:
        if not self.method or len(self.method) > 80:
            raise ValueError("method must contain 1..80 characters")
        if len(self.detail) > 500:
            raise ValueError("detail must be at most 500 characters")


@dataclass(frozen=True, slots=True)
class ModelCapabilityProfile:
    provider_id: str
    model_id: str
    protocol: str
    context_limit: int | None
    output_limit: int | None
    capabilities: Mapping[Capability, CapabilityEvidence]
    profile_version: int = 1

    def __post_init__(self) -> None:
        for name, value in (("provider_id", self.provider_id), ("model_id", self.model_id),
                            ("protocol", self.protocol)):
            if not value or len(value) > 200:
                raise ValueError(f"{name} must contain 1..200 characters")
        for name, value in (("context_limit", self.context_limit),
                            ("output_limit", self.output_limit)):
            if value is not None and (isinstance(value, bool) or not isinstance(value, int)
                                      or value <= 0):
                raise ValueError(f"{name} must be a positive integer or None")
        if self.profile_version != 1:
            raise ValueError("unsupported capability profile version")
        if any(not isinstance(k, Capability) or not isinstance(v, CapabilityEvidence)
               for k, v in self.capabilities.items()):
            raise ValueError("capabilities must map Capability to CapabilityEvidence")

    def supports(self, capability: Capability) -> bool:
        evidence = self.capabilities.get(capability)
        return evidence is not None and evidence.support is Support.SUPPORTED

    def to_dict(self) -> dict[str, object]:
        return {
            "profile_version": self.profile_version,
            "provider_id": self.provider_id,
            "model_id": self.model_id,
            "protocol": self.protocol,
            "context_limit": self.context_limit,
            "output_limit": self.output_limit,
            "capabilities": {
                key.value: asdict(value) | {"support": value.support.value}
                for key, value in sorted(self.capabilities.items(), key=lambda item: item[0].value)
            },
        }


Probe = Callable[[], Awaitable[bool]]


async def probe_capabilities(
    probes: Mapping[Capability, Probe], *, timeout_seconds: float = 5.0
) -> dict[Capability, CapabilityEvidence]:
    """Run isolated, caller-defined contract probes; failures become UNKNOWN.

    The probe must use synthetic payloads and must not receive prompts, files,
    credentials, or tool data. Cancellation is propagated rather than hidden.
    Each probe is isolated: an unexpected adapter exception cannot suppress
    evidence from other probes. Exception text is never persisted.
    """
    if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
        raise ValueError("timeout_seconds must be a finite positive number")

    async def run_one(capability: Capability, probe: Probe) -> tuple[Capability, CapabilityEvidence]:
        try:
            result = await asyncio.wait_for(probe(), timeout=timeout_seconds)
        except asyncio.CancelledError:
            raise
        except Exception:
            return capability, CapabilityEvidence(Support.UNKNOWN, "contract_probe", "probe failed")
        if not isinstance(result, bool):
            return capability, CapabilityEvidence(Support.UNKNOWN, "contract_probe",
                                                  "probe returned a non-boolean result")
        return capability, CapabilityEvidence(
            Support.SUPPORTED if result else Support.UNSUPPORTED, "contract_probe"
        )

    results = await asyncio.gather(*(run_one(cap, probe) for cap, probe in probes.items()))
    return dict(results)

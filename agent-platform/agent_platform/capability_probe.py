"""Bounded, deterministic orchestration for provider capability probes.

Adapters supply isolated probes for one exact model. Probe exceptions and
timeouts become UNKNOWN; cancellation propagates. No prompt or repository data
is accepted by this API.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic
from typing import Awaitable, Callable, Mapping

from agent_platform.provider_capabilities import (
    CapabilityProfile,
    Support,
    profile_from_probe,
)

Probe = Callable[[], Awaitable[bool]]


@dataclass(frozen=True, slots=True)
class ProbeObservation:
    feature: str
    support: Support
    duration_ms: int
    failure_kind: str | None = None


@dataclass(frozen=True, slots=True)
class ProbeRun:
    profile: CapabilityProfile
    observations: tuple[ProbeObservation, ...]


class CapabilityProbeRunner:
    """Run independent feature probes with bounded concurrency and deadlines."""

    def __init__(self, *, timeout_seconds: float = 8.0, max_concurrency: int = 3) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not 0 < timeout_seconds <= 60
        ):
            raise ValueError("timeout_seconds must be a finite number in (0, 60]")
        if (
            isinstance(max_concurrency, bool)
            or not isinstance(max_concurrency, int)
            or not 1 <= max_concurrency <= 16
        ):
            raise ValueError("max_concurrency must be an integer in [1, 16]")
        self.timeout_seconds = timeout_seconds
        self.max_concurrency = max_concurrency

    async def run(
        self,
        *,
        provider_id: str,
        model_id: str,
        api_protocol: str,
        probes: Mapping[str, Probe],
        context_limit: int | None = None,
        output_limit: int | None = None,
    ) -> ProbeRun:
        if not isinstance(probes, Mapping) or not probes:
            raise ValueError("at least one feature probe is required")
        from agent_platform.provider_capabilities import SUPPORTED_FEATURES

        # Reject malformed model metadata before any provider adapter can make
        # a network request. CapabilityProfile performs the same checks when
        # constructed, but that is too late: probes have already run by then.
        for field, value in (
            ("provider_id", provider_id),
            ("model_id", model_id),
            ("api_protocol", api_protocol),
        ):
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 128
            ):
                raise ValueError(
                    f"{field} must be a non-empty string "
                    "of at most 128 chars"
                )

        for field, value in (
            ("context_limit", context_limit),
            ("output_limit", output_limit),
        ):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value <= 0
            ):
                raise ValueError(
                    f"{field} must be a positive integer or None"
                )


        if (
            context_limit is not None
            and output_limit is not None
            and output_limit > context_limit
        ):
            raise ValueError("output_limit cannot exceed context_limit")

        invalid_names = [
            name for name in probes
            if not isinstance(name, str) or not name or name not in SUPPORTED_FEATURES
        ]
        if invalid_names:
            raise ValueError("unknown or invalid capability probe names")
        if any(not callable(probe) for probe in probes.values()):
            raise ValueError("every capability probe must be callable")
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def execute(feature: str, probe: Probe) -> ProbeObservation:
            started = monotonic()
            async with semaphore:
                try:
                    result = await asyncio.wait_for(probe(), self.timeout_seconds)
                except asyncio.CancelledError:
                    raise
                except TimeoutError:
                    return ProbeObservation(
                        feature, Support.UNKNOWN,
                        round((monotonic() - started) * 1000), "timeout",
                    )
                except Exception as exc:
                    # Keep only the exception type. Provider SDK exception text
                    # may contain request URLs, headers or credentials.
                    return ProbeObservation(
                        feature, Support.UNKNOWN,
                        round((monotonic() - started) * 1000),
                        type(exc).__name__[:80],
                    )
            if type(result) is not bool:
                return ProbeObservation(
                    feature, Support.UNKNOWN,
                    round((monotonic() - started) * 1000), "invalid_probe_result",
                )
            return ProbeObservation(
                feature,
                Support.SUPPORTED if result else Support.UNSUPPORTED,
                round((monotonic() - started) * 1000),
            )

        results = await asyncio.gather(
            *(execute(feature, probe) for feature, probe in sorted(probes.items()))
        )
        evidence = {
            observation.feature: observation.support is Support.SUPPORTED
            if observation.support is not Support.UNKNOWN else None
            for observation in results
        }
        profile = profile_from_probe(
            provider_id=provider_id,
            model_id=model_id,
            api_protocol=api_protocol,
            evidence=evidence,
            context_limit=context_limit,
            output_limit=output_limit,
        )
        return ProbeRun(profile=profile, observations=tuple(results))

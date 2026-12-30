"""Bounded provider-neutral model capability probes.

Adapters own protocol-specific probes; this module owns deadlines, cancellation,
tri-state normalization and safe failure classification. Probe failures never
become evidence that a feature is unsupported.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping

from .provider_capabilities import (
    SUPPORTED_FEATURES,
    CapabilityProfile,
    profile_from_probe,
)

Probe = Callable[[], Awaitable[bool]]


class CapabilityProbeRunner:
    """Run explicitly supplied feature probes with a per-probe deadline."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 8.0,
        total_timeout_seconds: float = 30.0,
    ) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not 0 < timeout_seconds <= 60
        ):
            raise ValueError("timeout_seconds must be in (0, 60]")
        if (
            isinstance(total_timeout_seconds, bool)
            or not isinstance(total_timeout_seconds, (int, float))
            or not 0 < total_timeout_seconds <= 300
        ):
            raise ValueError("total_timeout_seconds must be in (0, 300]")
        self.timeout_seconds = float(timeout_seconds)
        self.total_timeout_seconds = float(total_timeout_seconds)

    async def run(
        self,
        *,
        provider_id: str,
        model_id: str,
        api_protocol: str,
        probes: Mapping[str, Probe],
        context_limit: int | None = None,
        output_limit: int | None = None,
    ) -> tuple[CapabilityProfile, dict[str, str]]:
        """Return a profile and bounded failure categories, never exception text.

        Missing probes remain UNKNOWN. A probe must return literal bool; truthy
        values are deliberately not coerced. Cancellation propagates to caller.
        """
        if not isinstance(probes, Mapping):
            raise ValueError("probes must be a feature-to-callable mapping")

        # Preflight every entry before any adapter can perform network activity.
        CapabilityProfile(
            provider_id=provider_id,
            model_id=model_id,
            api_protocol=api_protocol,
            features={},
            context_limit=context_limit,
            output_limit=output_limit,
        )
        for feature, probe in probes.items():
            if (
                not isinstance(feature, str)
                or feature not in SUPPORTED_FEATURES
                or not callable(probe)
            ):
                raise ValueError("probe entries require supported feature names and callables")

        evidence: dict[str, object] = {}
        failures: dict[str, str] = {}
        deadline = asyncio.get_running_loop().time() + self.total_timeout_seconds
        for feature, probe in probes.items():
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                failures[feature] = "budget_exhausted"
                continue
            try:
                result = await asyncio.wait_for(
                    probe(), timeout=min(self.timeout_seconds, remaining)
                )
            except asyncio.CancelledError:
                raise
            except TimeoutError:
                failures[feature] = "timeout"
                continue
            except Exception:
                failures[feature] = "probe_error"
                continue
            if result is True or result is False:
                evidence[feature] = result
            else:
                failures[feature] = "invalid_probe_result"
        return (
            profile_from_probe(
                provider_id=provider_id,
                model_id=model_id,
                api_protocol=api_protocol,
                evidence=evidence,
                context_limit=context_limit,
                output_limit=output_limit,
            ),
            failures,
        )

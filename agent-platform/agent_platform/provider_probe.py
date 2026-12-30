"""Bounded, provider-neutral capability probe runner.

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

    def __init__(self, *, timeout_seconds: float = 8.0) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not 0 < timeout_seconds <= 60
        ):
            raise ValueError("timeout_seconds must be in (0, 60]")
        self.timeout_seconds = float(timeout_seconds)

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
        values are deliberately not coerced. Cancellation propagates to the
        caller instead of being converted into UNKNOWN.
        """
        if not isinstance(probes, Mapping):
            raise ValueError("probes must be a feature-to-callable mapping")

        # Validate all metadata and feature names before invoking any adapter.
        # Otherwise a malformed later entry could fail only after earlier probes
        # have already made network requests or consumed provider quota.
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
        for feature, probe in probes.items():
            try:
                result = await asyncio.wait_for(
                    probe(), timeout=self.timeout_seconds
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

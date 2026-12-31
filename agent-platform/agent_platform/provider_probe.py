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
    """Run adapter probes concurrently under per-probe and total deadlines."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 8.0,
        total_timeout_seconds: float = 30.0,
        max_concurrency: int = 4,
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
        if (
            isinstance(max_concurrency, bool)
            or not isinstance(max_concurrency, int)
            or not 1 <= max_concurrency <= 16
        ):
            raise ValueError("max_concurrency must be an integer in [1, 16]")
        self.timeout_seconds = float(timeout_seconds)
        self.total_timeout_seconds = float(total_timeout_seconds)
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
    ) -> tuple[CapabilityProfile, dict[str, str]]:
        """Return a profile and bounded failure categories, never exception text.

        Missing probes remain UNKNOWN. A probe must return literal bool; truthy
        values are deliberately not coerced. Cancellation propagates to caller.
        """
        if not isinstance(probes, Mapping):
            raise ValueError("probes must be a feature-to-callable mapping")

        # Validate the complete request before any adapter can perform I/O.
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

        semaphore = asyncio.Semaphore(self.max_concurrency)
        deadline = asyncio.get_running_loop().time() + self.total_timeout_seconds

        async def execute(feature: str, probe: Probe) -> tuple[str, object | None, str | None]:
            try:
                async with semaphore:
                    remaining = deadline - asyncio.get_running_loop().time()
                    if remaining <= 0:
                        return feature, None, "budget_exhausted"
                    result = await asyncio.wait_for(
                        probe(), timeout=min(self.timeout_seconds, remaining)
                    )
            except asyncio.CancelledError:
                raise
            except TimeoutError:
                return feature, None, "timeout"
            except Exception:
                return feature, None, "probe_error"
            if result is True or result is False:
                return feature, result, None
            return feature, None, "invalid_probe_result"

        tasks = [
            asyncio.create_task(execute(feature, probe))
            for feature, probe in probes.items()
        ]
        try:
            results = await asyncio.wait_for(
                asyncio.gather(*tasks), timeout=self.total_timeout_seconds
            )
        except asyncio.CancelledError:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
        except TimeoutError:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            results = [
                task.result() for task in tasks
                if task.done() and not task.cancelled() and task.exception() is None
            ]
            completed = {feature for feature, _, _ in results}
            results.extend(
                (feature, None, "budget_exhausted")
                for feature in probes if feature not in completed
            )

        evidence: dict[str, object] = {}
        failures: dict[str, str] = {}
        for feature, result, failure in results:
            if failure is not None:
                failures[feature] = failure
            else:
                evidence[feature] = result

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

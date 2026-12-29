"""Supervised, idempotency-keyed relay for the durable MCP audit outbox.

The relay retries audit delivery only. It never replays the external MCP call
represented by an event. Downstream consumers must deduplicate by event_id.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from .audit_outbox import SQLiteAuditOutbox

AuditConsumer = Callable[[str, str, dict[str, Any]], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class RelayReport:
    claimed: int
    completed: int
    delivery_errors: int
    stale_leases: int


class AuditOutboxRelay:
    """Deliver claimed audit events with bounded time and lease fencing."""

    def __init__(
        self,
        outbox: SQLiteAuditOutbox,
        consumer: AuditConsumer,
        *,
        batch_size: int = 25,
        lease_seconds: float = 60,
        delivery_timeout_seconds: float = 20,
        max_attempts: int = 5,
        idle_sleep_seconds: float = 1,
    ) -> None:
        if not callable(consumer):
            raise ValueError("consumer must be callable")
        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or not 1 <= batch_size <= 500:
            raise ValueError("batch_size must be an integer in [1, 500]")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, (int, float)) or not 1 <= lease_seconds <= 3600:
            raise ValueError("lease_seconds must be finite and in [1, 3600]")
        if isinstance(delivery_timeout_seconds, bool) or not isinstance(delivery_timeout_seconds, (int, float)) or not 0 < delivery_timeout_seconds < lease_seconds:
            raise ValueError("delivery timeout must be positive and shorter than lease")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
            raise ValueError("max_attempts must be an integer in [1, 100]")
        if isinstance(idle_sleep_seconds, bool) or not isinstance(idle_sleep_seconds, (int, float)) or not 0.05 <= idle_sleep_seconds <= 60:
            raise ValueError("idle sleep must be finite and in [0.05, 60]")
        self.outbox = outbox
        self.consumer = consumer
        self.batch_size = batch_size
        self.lease_seconds = float(lease_seconds)
        self.delivery_timeout_seconds = float(delivery_timeout_seconds)
        self.max_attempts = max_attempts
        self.idle_sleep_seconds = float(idle_sleep_seconds)

    async def run_once(self) -> RelayReport:
        """Deliver one batch using the outbox's real clock for claim and ack.

        The clock is intentionally not injectable here: allowing a caller to
        supply a synthetic claim timestamp and then deriving an acknowledgement
        timestamp from it could make an expired lease appear valid.
        Tests should control the outbox clock at its boundary instead.
        """
        claimed = await asyncio.to_thread(
            self.outbox.claim,
            limit=self.batch_size,
            lease_seconds=self.lease_seconds,
            max_attempts=self.max_attempts,
        )
        completed = errors = stale = 0
        for event in claimed:
            try:
                await asyncio.wait_for(
                    self.consumer(event["event_id"], event["operation_id"], event["payload"]),
                    timeout=self.delivery_timeout_seconds,
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                errors += 1
                continue
            finished = await asyncio.to_thread(
                self.outbox.finish,
                event["event_id"],
                "completed",
                lease_token=event["lease_token"],
            )
            if finished:
                completed += 1
            else:
                stale += 1
        return RelayReport(len(claimed), completed, errors, stale)

    async def run_forever(self) -> None:
        """Run until cancelled; cancellation leaves in-flight leases recoverable."""
        while True:
            report = await self.run_once()
            if report.claimed == 0:
                await asyncio.sleep(self.idle_sleep_seconds)

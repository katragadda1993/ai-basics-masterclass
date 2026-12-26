"""Deterministic Chat Completions tool-loop harness for contract tests.

This adapter performs no network I/O. The supplied executor must be the same
authorization/approval-gated dispatcher used by a real provider adapter.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agent_platform.provider_contracts import (
    NormalizedToolResult,
    ProviderProtocolError,
    associate_tool_results,
    normalize_chat_completion,
)

ToolExecutor = Callable[[str, Mapping[str, Any]], Awaitable[Mapping[str, Any]]]


@dataclass(frozen=True, slots=True)
class MockRunResult:
    content: str | None
    transcript: tuple[Mapping[str, Any], ...]
    tool_calls_executed: int
    rounds: int


class MockChatCompletionProvider:
    """Replay scripted provider responses and exercise real tool-loop contracts.

    Each scripted response is one Chat Completions payload. Tool calls are
    normalized before dispatch, executed sequentially, and returned by exact
    call ID. A response without tool calls terminates the run. Limits fail
    closed before dispatch; call IDs cannot be replayed within one run.
    """

    def __init__(
        self,
        responses: Sequence[Mapping[str, Any]],
        *,
        max_rounds: int = 8,
        max_tool_calls: int = 32,
        tool_timeout_seconds: float = 30.0,
    ) -> None:
        if (
            isinstance(max_rounds, bool)
            or not isinstance(max_rounds, int)
            or not 1 <= max_rounds <= 64
        ):
            raise ValueError("max_rounds must be an integer in [1, 64]")
        if (
            isinstance(max_tool_calls, bool)
            or not isinstance(max_tool_calls, int)
            or not 1 <= max_tool_calls <= 256
        ):
            raise ValueError("max_tool_calls must be an integer in [1, 256]")
        if not responses:
            raise ValueError("at least one scripted response is required")
        if (
            isinstance(tool_timeout_seconds, bool)
            or not isinstance(tool_timeout_seconds, (int, float))
            or not 0 < tool_timeout_seconds <= 300
        ):
            raise ValueError("tool_timeout_seconds must be in (0, 300]")
        self._responses = tuple(responses)
        self.max_rounds = max_rounds
        self.max_tool_calls = max_tool_calls
        self.tool_timeout_seconds = float(tool_timeout_seconds)

    async def run(self, execute_tool: ToolExecutor) -> MockRunResult:
        transcript: list[Mapping[str, Any]] = []
        seen_call_ids: set[str] = set()
        executed = 0

        for round_number, payload in enumerate(self._responses, start=1):
            if round_number > self.max_rounds:
                raise ProviderProtocolError("mock tool loop exceeded round limit")
            turn = normalize_chat_completion(payload)
            transcript.append({
                "role": "assistant",
                "content": turn.content,
                "tool_calls": tuple(
                    {"id": call.call_id, "name": call.name, "arguments": dict(call.arguments)}
                    for call in turn.tool_calls
                ),
            })
            if not turn.tool_calls:
                return MockRunResult(
                    content=turn.content,
                    transcript=tuple(transcript),
                    tool_calls_executed=executed,
                    rounds=round_number,
                )

            if executed + len(turn.tool_calls) > self.max_tool_calls:
                raise ProviderProtocolError("mock tool loop exceeded tool-call limit")
            for call in turn.tool_calls:
                if call.call_id in seen_call_ids:
                    raise ProviderProtocolError("tool call ID was replayed within the run")
                seen_call_ids.add(call.call_id)

            raw_results: list[Mapping[str, Any]] = []
            for call in turn.tool_calls:
                # The callback is the security boundary. It must independently
                # enforce grants, schemas, approvals, and audit requirements.
                try:
                    result = await asyncio.wait_for(
                        execute_tool(call.name, call.arguments),
                        timeout=self.tool_timeout_seconds,
                    )
                except asyncio.TimeoutError as exc:
                    raise ProviderProtocolError("tool executor timed out") from exc
                if not isinstance(result, Mapping):
                    raise ProviderProtocolError("tool executor result must be an object")
                raw_results.append({
                    "tool_call_id": call.call_id,
                    "content": result.get("content"),
                    "is_error": result.get("is_error", False),
                })
                executed += 1

            associated: tuple[NormalizedToolResult, ...] = associate_tool_results(
                turn.tool_calls, raw_results
            )
            transcript.extend({
                "role": "tool",
                "tool_call_id": result.call_id,
                "content": result.content,
                "is_error": result.is_error,
            } for result in associated)

        raise ProviderProtocolError("script ended before the assistant completed")

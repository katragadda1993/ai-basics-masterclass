"""Strict assembler for Chat Completions streaming deltas.

This module only assembles protocol fragments. It never executes tool calls.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class AssembledToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class AssembledTurn:
    content: str
    tool_calls: tuple[AssembledToolCall, ...]
    finish_reason: str


class StreamAssemblyError(ValueError):
    """Raised when a provider stream is incomplete or internally inconsistent."""


class ChatCompletionStreamAssembler:
    """Bounded, deterministic assembler for OpenAI-shaped streaming chunks."""

    def __init__(self, *, max_bytes: int = 1_000_000) -> None:
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        self._max_bytes = max_bytes
        self._content: list[str] = []
        self._calls: dict[int, dict[str, str]] = {}
        self._finish_reason: str | None = None
        self._bytes = 0
        self._finished = False

    def _append(self, current: str, fragment: Any, field: str) -> str:
        if not isinstance(fragment, str):
            raise StreamAssemblyError(f"{field} fragment must be a string")
        self._bytes += len(fragment.encode("utf-8"))
        if self._bytes > self._max_bytes:
            raise StreamAssemblyError("stream exceeds configured size limit")
        return current + fragment

    def feed(self, chunk: dict[str, Any]) -> None:
        if self._finished:
            raise StreamAssemblyError("cannot feed a completed stream")
        if not isinstance(chunk, dict):
            raise StreamAssemblyError("stream chunk must be an object")
        choices = chunk.get("choices")
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            raise StreamAssemblyError("each chunk must contain exactly one choice")
        choice = choices[0]
        if choice.get("index", 0) != 0:
            raise StreamAssemblyError("only choice index 0 is supported")
        delta = choice.get("delta", {})
        if not isinstance(delta, dict):
            raise StreamAssemblyError("delta must be an object")
        if "content" in delta and delta["content"] is not None:
            self._content.append(self._append("", delta["content"], "content"))
        calls = delta.get("tool_calls", [])
        if not isinstance(calls, list):
            raise StreamAssemblyError("tool_calls delta must be a list")
        for call in calls:
            if not isinstance(call, dict):
                raise StreamAssemblyError("tool call fragment must be an object")
            index = call.get("index")
            if isinstance(index, bool) or not isinstance(index, int) or index < 0 or index > 127:
                raise StreamAssemblyError("tool call index is invalid")
            state = self._calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
            if call.get("id") is not None:
                state["id"] = self._append(state["id"], call["id"], "tool call id")
            function = call.get("function", {})
            if not isinstance(function, dict):
                raise StreamAssemblyError("tool function fragment must be an object")
            if function.get("name") is not None:
                state["name"] = self._append(state["name"], function["name"], "tool name")
            if function.get("arguments") is not None:
                state["arguments"] = self._append(
                    state["arguments"], function["arguments"], "tool arguments"
                )
        reason = choice.get("finish_reason")
        if reason is not None:
            if not isinstance(reason, str) or not reason:
                raise StreamAssemblyError("finish_reason must be a non-empty string")
            if self._finish_reason is not None and self._finish_reason != reason:
                raise StreamAssemblyError("conflicting finish reasons")
            self._finish_reason = reason
            self._finished = True

    def finalize(self) -> AssembledTurn:
        if not self._finished or self._finish_reason is None:
            raise StreamAssemblyError("stream ended without a finish reason")
        if self._finish_reason not in {"stop", "tool_calls", "length"}:
            raise StreamAssemblyError(f"unsupported finish reason: {self._finish_reason}")
        if self._calls and self._finish_reason != "tool_calls":
            raise StreamAssemblyError("tool calls require finish_reason='tool_calls'")
        calls: list[AssembledToolCall] = []
        ids: set[str] = set()
        for index in sorted(self._calls):
            state = self._calls[index]
            if not state["id"] or not state["name"]:
                raise StreamAssemblyError(f"tool call {index} is missing id or name")
            if state["id"] in ids:
                raise StreamAssemblyError("duplicate tool call id")
            ids.add(state["id"])
            try:
                arguments = json.loads(state["arguments"])
            except (json.JSONDecodeError, TypeError) as exc:
                raise StreamAssemblyError(f"tool call {index} has malformed or truncated arguments") from exc
            if not isinstance(arguments, dict):
                raise StreamAssemblyError(f"tool call {index} arguments must decode to an object")
            calls.append(AssembledToolCall(state["id"], state["name"], arguments))
        return AssembledTurn("".join(self._content), tuple(calls), self._finish_reason)

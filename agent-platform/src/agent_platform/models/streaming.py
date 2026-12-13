"""Bounded assembler for normalized Chat Completions streaming chunks.

Provider adapters normalize native chunks before calling this class. Tool calls are
never returned until a terminal finish reason is observed and every call validates.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from agent_platform.models.protocol_contract import NormalizedToolCall, ProviderProtocolError


@dataclass(slots=True)
class _CallBuffer:
    call_id: str = ""
    name: str = ""
    arguments: str = ""


@dataclass(frozen=True, slots=True)
class AssembledResponse:
    content: str
    tool_calls: tuple[NormalizedToolCall, ...]
    finish_reason: str


@dataclass(slots=True)
class ToolStreamAssembler:
    """Assemble one-choice normalized chunks under strict resource and state limits."""

    max_calls: int = 32
    max_argument_bytes: int = 65_536
    max_content_chars: int = 1_000_000
    _calls: dict[int, _CallBuffer] = field(default_factory=dict, init=False)
    _content: list[str] = field(default_factory=list, init=False)
    _content_size: int = field(default=0, init=False)
    _argument_size: int = field(default=0, init=False)
    _finish_reason: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        limits = (self.max_calls, self.max_argument_bytes, self.max_content_chars)
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 1 for value in limits):
            raise ValueError("stream resource limits must be positive integers")

    def feed(self, chunk: object) -> AssembledResponse | None:
        """Consume one normalized chunk; return a response only on a valid terminal chunk."""
        if self._finish_reason is not None:
            raise ProviderProtocolError("Chunk received after terminal finish reason")
        if not isinstance(chunk, dict):
            raise ProviderProtocolError("Stream chunk must be an object")
        choices = chunk.get("choices")
        if not isinstance(choices, list):
            raise ProviderProtocolError("Stream choices must be a list")
        if not choices:
            return None
        if len(choices) != 1 or not isinstance(choices[0], dict):
            raise ProviderProtocolError("Expected exactly one normalized stream choice")
        choice = choices[0]
        delta = choice.get("delta", {})
        if not isinstance(delta, dict):
            raise ProviderProtocolError("Stream delta must be an object")
        content = delta.get("content")
        if content is not None:
            if not isinstance(content, str):
                raise ProviderProtocolError("Stream content delta must be text")
            self._content_size += len(content)
            if self._content_size > self.max_content_chars:
                raise ProviderProtocolError("Stream content exceeds configured limit")
            self._content.append(content)
        calls = delta.get("tool_calls", [])
        if not isinstance(calls, list):
            raise ProviderProtocolError("Stream tool_calls must be a list")
        for fragment in calls:
            self._append_call(fragment)
        reason = choice.get("finish_reason")
        if reason is None:
            return None
        if not isinstance(reason, str) or reason not in {"stop", "tool_calls", "length", "content_filter"}:
            raise ProviderProtocolError("Unknown stream finish reason")
        self._finish_reason = reason
        if reason in {"length", "content_filter"}:
            raise ProviderProtocolError(f"Provider terminated stream with {reason}")
        return self._finalize(reason)

    def _append_call(self, fragment: object) -> None:
        if not isinstance(fragment, dict):
            raise ProviderProtocolError("Tool-call delta must be an object")
        index = fragment.get("index")
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < self.max_calls:
            raise ProviderProtocolError("Tool-call delta index is outside the configured limit")
        if index not in self._calls:
            if len(self._calls) >= self.max_calls:
                raise ProviderProtocolError("Stream exceeds tool-call count limit")
            self._calls[index] = _CallBuffer()
        buffer = self._calls[index]
        call_id = fragment.get("id")
        if call_id is not None:
            if not isinstance(call_id, str) or not call_id:
                raise ProviderProtocolError("Tool-call ID fragment is invalid")
            if buffer.call_id and buffer.call_id != call_id:
                raise ProviderProtocolError("Tool-call ID changed during stream")
            buffer.call_id = call_id
        function = fragment.get("function", {})
        if not isinstance(function, dict):
            raise ProviderProtocolError("Tool function delta must be an object")
        name = function.get("name")
        if name is not None:
            if not isinstance(name, str):
                raise ProviderProtocolError("Tool name fragment must be text")
            buffer.name += name
            if len(buffer.name) > 200:
                raise ProviderProtocolError("Tool name exceeds configured limit")
        arguments = function.get("arguments")
        if arguments is not None:
            if not isinstance(arguments, str):
                raise ProviderProtocolError("Tool arguments fragment must be text")
            self._argument_size += len(arguments.encode("utf-8"))
            if self._argument_size > self.max_argument_bytes:
                raise ProviderProtocolError("Stream arguments exceed configured limit")
            buffer.arguments += arguments

    def _finalize(self, reason: str) -> AssembledResponse:
        if reason == "stop" and self._calls:
            raise ProviderProtocolError("Tool calls present with non-tool finish reason")
        if reason == "tool_calls" and not self._calls:
            raise ProviderProtocolError("Tool finish reason without tool calls")
        normalized: list[NormalizedToolCall] = []
        ids: set[str] = set()
        for index in sorted(self._calls):
            item = self._calls[index]
            if not item.call_id or item.call_id in ids or not item.name:
                raise ProviderProtocolError("Stream ended with incomplete or duplicate tool call")
            try:
                args: Any = json.loads(item.arguments)
            except (json.JSONDecodeError, RecursionError) as exc:
                raise ProviderProtocolError("Stream ended with malformed/truncated arguments") from exc
            if not isinstance(args, dict):
                raise ProviderProtocolError("Stream arguments must decode to an object")
            ids.add(item.call_id)
            normalized.append(NormalizedToolCall(item.call_id, item.name, args))
        return AssembledResponse("".join(self._content), tuple(normalized), reason)

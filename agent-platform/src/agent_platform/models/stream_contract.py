"""Incremental assembler for OpenAI Chat-Completions-style SSE deltas.

Provider adapters must feed decoded JSON events here. This module does not perform
network I/O and does not assume that an endpoint supports this protocol.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from agent_platform.models.protocol_contract import (
    NormalizedAssistantTurn,
    NormalizedToolCall,
    ProviderProtocolError,
)


@dataclass(slots=True)
class _Call:
    call_id: str = ""
    name: str = ""
    arguments: str = ""


@dataclass(slots=True)
class ChatStreamAssembler:
    """Bounded, single-choice streaming accumulator; finalize exactly once."""

    max_events: int = 20_000
    max_argument_chars: int = 256_000
    max_content_chars: int = 1_000_000
    _calls: dict[int, _Call] = field(default_factory=dict)
    _content: list[str] = field(default_factory=list)
    _content_size: int = 0
    _events: int = 0
    _finish_reason: str | None = None
    _finished: bool = False

    def feed(self, event: object) -> None:
        if self._finished:
            raise ProviderProtocolError("stream already finalized")
        self._events += 1
        if self._events > self.max_events:
            raise ProviderProtocolError("stream event limit exceeded")
        if self._finish_reason is not None:
            raise ProviderProtocolError("stream event received after terminal finish_reason")
        if not isinstance(event, dict):
            raise ProviderProtocolError("stream event must be an object")
        choices = event.get("choices")
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            raise ProviderProtocolError("stream event must contain exactly one choice")
        choice = choices[0]
        delta = choice.get("delta", {})
        if not isinstance(delta, dict):
            raise ProviderProtocolError("stream delta must be an object")
        content = delta.get("content")
        if content is not None:
            if not isinstance(content, str):
                raise ProviderProtocolError("stream content delta must be text")
            self._content_size += len(content)
            if self._content_size > self.max_content_chars:
                raise ProviderProtocolError("stream content limit exceeded")
            self._content.append(content)
        raw_calls = delta.get("tool_calls", [])
        if not isinstance(raw_calls, list):
            raise ProviderProtocolError("stream tool_calls delta must be a list")
        for raw in raw_calls:
            if not isinstance(raw, dict):
                raise ProviderProtocolError("stream tool call delta must be an object")
            index = raw.get("index")
            if not isinstance(index, int) or isinstance(index, bool) or index < 0 or index > 127:
                raise ProviderProtocolError("stream tool call index is invalid")
            call = self._calls.setdefault(index, _Call())
            call_id = raw.get("id")
            if call_id is not None:
                if not isinstance(call_id, str):
                    raise ProviderProtocolError("stream tool call id fragment must be text")
                call.call_id += call_id
            function = raw.get("function", {})
            if not isinstance(function, dict):
                raise ProviderProtocolError("stream function delta must be an object")
            name = function.get("name")
            if name is not None:
                if not isinstance(name, str):
                    raise ProviderProtocolError("stream function name fragment must be text")
                call.name += name
            arguments = function.get("arguments")
            if arguments is not None:
                if not isinstance(arguments, str):
                    raise ProviderProtocolError("stream argument fragment must be text")
                call.arguments += arguments
                if len(call.arguments) > self.max_argument_chars:
                    raise ProviderProtocolError("stream tool argument limit exceeded")
        reason = choice.get("finish_reason")
        if reason is not None:
            if not isinstance(reason, str):
                raise ProviderProtocolError("stream finish_reason must be text or null")
            if self._finish_reason is not None and self._finish_reason != reason:
                raise ProviderProtocolError("stream finish_reason changed")
            self._finish_reason = reason

    def finalize(self) -> NormalizedAssistantTurn:
        if self._finished:
            raise ProviderProtocolError("stream already finalized")
        self._finished = True
        calls: list[NormalizedToolCall] = []
        seen: set[str] = set()
        for index in sorted(self._calls):
            item = self._calls[index]
            if not item.call_id or item.call_id in seen or not item.name:
                raise ProviderProtocolError("stream tool call identity is missing or duplicated")
            try:
                arguments: Any = json.loads(item.arguments)
            except (json.JSONDecodeError, TypeError) as exc:
                raise ProviderProtocolError("stream tool arguments are malformed or truncated") from exc
            if not isinstance(arguments, dict):
                raise ProviderProtocolError("stream tool arguments must decode to an object")
            seen.add(item.call_id)
            calls.append(NormalizedToolCall(item.call_id, item.name, arguments))
        if calls and self._finish_reason not in ("tool_calls", "function_call", None):
            raise ProviderProtocolError("stream tool calls conflict with finish reason")
        return NormalizedAssistantTurn(
            "".join(self._content) if self._content else None,
            tuple(calls),
            self._finish_reason,
        )

from __future__ import annotations

import pytest

from agent_platform.models.protocol_contract import ProviderProtocolError
from agent_platform.models.streaming import ToolStreamAssembler


def chunk(delta: dict[str, object], finish: str | None = None) -> dict[str, object]:
    return {"choices": [{"delta": delta, "finish_reason": finish}]}


def test_interleaved_parallel_calls_assemble_by_index_and_finish_reason() -> None:
    stream = ToolStreamAssembler()
    assert stream.feed(chunk({"tool_calls": [
        {"index": 1, "id": "b", "function": {"name": "read", "arguments": '{"p"'}}
    ]})) is None
    assert stream.feed(chunk({"tool_calls": [
        {"index": 0, "id": "a", "function": {"name": "list", "arguments": "{}"}},
        {"index": 1, "function": {"arguments": ':"x"}'}}
    ]})) is None
    result = stream.feed(chunk({}, "tool_calls"))
    assert result is not None
    assert [(x.call_id, x.name, x.arguments) for x in result.tool_calls] == [
        ("a", "list", {}), ("b", "read", {"p": "x"})
    ]


def test_usage_only_chunk_and_content_stream() -> None:
    stream = ToolStreamAssembler()
    assert stream.feed({"choices": [], "usage": {"total_tokens": 2}}) is None
    assert stream.feed(chunk({"content": "hello"})) is None
    result = stream.feed(chunk({"content": " world"}, "stop"))
    assert result is not None and result.content == "hello world"
    assert result.tool_calls == ()


@pytest.mark.parametrize("terminal", ["length", "content_filter"])
def test_incomplete_terminal_finish_fails_closed(terminal: str) -> None:
    stream = ToolStreamAssembler()
    with pytest.raises(ProviderProtocolError):
        stream.feed(chunk({}, terminal))


def test_truncated_arguments_rejected_at_terminal_chunk() -> None:
    stream = ToolStreamAssembler()
    stream.feed(chunk({"tool_calls": [
        {"index": 0, "id": "a", "function": {"name": "run", "arguments": '{"x":'}}
    ]}))
    with pytest.raises(ProviderProtocolError):
        stream.feed(chunk({}, "tool_calls"))


def test_chunk_after_terminal_is_rejected() -> None:
    stream = ToolStreamAssembler()
    stream.feed(chunk({}, "stop"))
    with pytest.raises(ProviderProtocolError):
        stream.feed(chunk({"content": "late"}))


def test_argument_budget_applies_before_finalization() -> None:
    stream = ToolStreamAssembler(max_argument_bytes=3)
    with pytest.raises(ProviderProtocolError):
        stream.feed(chunk({"tool_calls": [
            {"index": 0, "id": "a", "function": {"name": "x", "arguments": "{} "}}
        ]}))


@pytest.mark.parametrize("kwargs", [
    {"max_calls": 0}, {"max_calls": True}, {"max_calls": 1.5},
    {"max_argument_bytes": False}, {"max_content_chars": "100"},
])
def test_resource_limits_must_be_positive_integers(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="positive integers"):
        ToolStreamAssembler(**kwargs)  # type: ignore[arg-type]


def test_sparse_or_unbounded_call_index_is_rejected() -> None:
    stream = ToolStreamAssembler(max_calls=2)
    with pytest.raises(ProviderProtocolError, match="index"):
        stream.feed(chunk({"tool_calls": [
            {"index": 2**31, "id": "x", "function": {"name": "run", "arguments": "{}"}}
        ]}))


def test_non_string_finish_reason_is_protocol_error() -> None:
    stream = ToolStreamAssembler()
    with pytest.raises(ProviderProtocolError):
        stream.feed(chunk({}, []))  # type: ignore[arg-type]

from __future__ import annotations

import pytest

from agent_platform.models.protocol_contract import ProviderProtocolError
from agent_platform.models.stream_contract import ChatStreamAssembler


def delta(content: str | None = None, calls: list[dict[str, object]] | None = None,
          finish: str | None = None) -> dict[str, object]:
    value: dict[str, object] = {"delta": {"tool_calls": calls or []}, "finish_reason": finish}
    if content is not None:
        value["delta"] = {"content": content, "tool_calls": calls or []}
    return {"choices": [value]}


def fragment(index: int, call_id: str | None = None, name: str | None = None,
             arguments: str | None = None) -> dict[str, object]:
    function: dict[str, object] = {}
    if name is not None:
        function["name"] = name
    if arguments is not None:
        function["arguments"] = arguments
    item: dict[str, object] = {"index": index, "function": function}
    if call_id is not None:
        item["id"] = call_id
    return item


def test_stream_assembles_content_and_interleaved_tool_calls() -> None:
    stream = ChatStreamAssembler()
    stream.feed(delta("Checking "))
    stream.feed(delta("now"))
    stream.feed(delta(calls=[fragment(1, "call_b", "read", '{"path":'),
                             fragment(0, "call_a", "lookup", '{"q":')]))
    stream.feed(delta(calls=[fragment(0, arguments='"x"}'),
                             fragment(1, arguments='"README"}')]))
    stream.feed(delta(finish="tool_calls"))
    turn = stream.finalize()
    assert turn.content == "Checking now"
    assert [(c.call_id, c.name, c.arguments) for c in turn.tool_calls] == [
        ("call_a", "lookup", {"q": "x"}), ("call_b", "read", {"path": "README"})
    ]


def test_truncated_stream_arguments_fail_closed() -> None:
    stream = ChatStreamAssembler()
    stream.feed(delta(calls=[fragment(0, "id", "lookup", '{"q":')]))
    with pytest.raises(ProviderProtocolError, match="malformed or truncated"):
        stream.finalize()


def test_duplicate_stream_ids_are_rejected() -> None:
    stream = ChatStreamAssembler()
    stream.feed(delta(calls=[fragment(0, "same", "one", "{}"),
                             fragment(1, "same", "two", "{}")]))
    with pytest.raises(ProviderProtocolError, match="duplicated"):
        stream.finalize()


def test_stream_limits_are_enforced_before_accumulation() -> None:
    stream = ChatStreamAssembler(max_argument_chars=4)
    with pytest.raises(ProviderProtocolError, match="argument limit"):
        stream.feed(delta(calls=[fragment(0, "id", "f", '{"long":1}')]))


def test_stream_cannot_be_reused_after_finalize() -> None:
    stream = ChatStreamAssembler()
    stream.feed(delta("ok"))
    assert stream.finalize().content == "ok"
    with pytest.raises(ProviderProtocolError, match="finalized"):
        stream.feed(delta("again"))


def test_stream_rejects_events_after_terminal_finish_reason() -> None:
    stream = ChatStreamAssembler()
    stream.feed(delta("complete", finish="stop"))
    with pytest.raises(ProviderProtocolError, match="after terminal finish_reason"):
        stream.feed(delta("late fragment"))


def test_stream_rejects_tool_call_after_terminal_finish_reason() -> None:
    stream = ChatStreamAssembler()
    stream.feed(delta(finish="stop"))
    with pytest.raises(ProviderProtocolError, match="after terminal finish_reason"):
        stream.feed(delta(calls=[fragment(0, "late", "dangerous", "{}")]))

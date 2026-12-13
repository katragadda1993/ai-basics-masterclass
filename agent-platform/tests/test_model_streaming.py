from __future__ import annotations

import pytest

from agent_platform.models.streaming import ChatCompletionStreamAssembler, StreamAssemblyError


def chunk(delta: dict, finish: str | None = None) -> dict:
    return {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


def test_assembles_content_and_multiple_fragmented_tool_calls() -> None:
    stream = ChatCompletionStreamAssembler()
    stream.feed(chunk({"content": "checking "}))
    stream.feed(chunk({"content": "files"}))
    stream.feed(chunk({"tool_calls": [
        {"index": 1, "id": "call_b", "function": {"name": "read_", "arguments": '{"path":'}},
        {"index": 0, "id": "call_a", "function": {"name": "list", "arguments": '{}'}},
    ]}))
    stream.feed(chunk({"tool_calls": [
        {"index": 1, "function": {"name": "file", "arguments": '"README.md"}'}},
        {"index": 0, "function": {"name": "_files", "arguments": ""}},
    ]}, "tool_calls"))
    result = stream.finalize()
    assert result.content == "checking files"
    assert [(c.id, c.name, c.arguments) for c in result.tool_calls] == [
        ("call_a", "list_files", {}), ("call_b", "read_file", {"path": "README.md"})
    ]


def test_rejects_missing_finish_and_truncated_arguments() -> None:
    stream = ChatCompletionStreamAssembler()
    stream.feed(chunk({"tool_calls": [
        {"index": 0, "id": "call_x", "function": {"name": "write", "arguments": '{"x":'}}
    ]}, "tool_calls"))
    with pytest.raises(StreamAssemblyError, match="truncated"):
        stream.finalize()


def test_rejects_duplicate_ids_and_non_object_arguments() -> None:
    duplicate = ChatCompletionStreamAssembler()
    duplicate.feed(chunk({"tool_calls": [
        {"index": 0, "id": "same", "function": {"name": "a", "arguments": "{}"}},
        {"index": 1, "id": "same", "function": {"name": "b", "arguments": "{}"}},
    ]}, "tool_calls"))
    with pytest.raises(StreamAssemblyError, match="duplicate"):
        duplicate.finalize()

    scalar = ChatCompletionStreamAssembler()
    scalar.feed(chunk({"tool_calls": [
        {"index": 0, "id": "scalar", "function": {"name": "a", "arguments": "[]"}}
    ]}, "tool_calls"))
    with pytest.raises(StreamAssemblyError, match="object"):
        scalar.finalize()


def test_rejects_size_overflow_and_chunks_after_finish() -> None:
    stream = ChatCompletionStreamAssembler(max_bytes=2)
    with pytest.raises(StreamAssemblyError, match="size limit"):
        stream.feed(chunk({"content": "abc"}))

    complete = ChatCompletionStreamAssembler()
    complete.feed(chunk({"content": "ok"}, "stop"))
    with pytest.raises(StreamAssemblyError, match="completed"):
        complete.feed(chunk({"content": "late"}))


def test_requires_tool_calls_finish_reason_for_tool_payload() -> None:
    stream = ChatCompletionStreamAssembler()
    stream.feed(chunk({"tool_calls": [
        {"index": 0, "id": "call", "function": {"name": "x", "arguments": "{}"}}
    ]}, "stop"))
    with pytest.raises(StreamAssemblyError, match="tool_calls"):
        stream.finalize()

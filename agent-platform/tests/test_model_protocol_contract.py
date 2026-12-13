from __future__ import annotations

import pytest

from agent_platform.models.protocol_contract import (
    ProviderProtocolError,
    normalize_chat_completion,
    validate_tool_result_association,
)


def response(calls: list[dict[str, object]], reason: str = "tool_calls") -> dict[str, object]:
    return {"choices": [{"finish_reason": reason, "message": {"content": None, "tool_calls": calls}}]}


def call(call_id: str, name: str = "lookup", arguments: str = '{"q":"x"}') -> dict[str, object]:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


def test_multiple_tool_calls_keep_ids_and_arguments() -> None:
    turn = normalize_chat_completion(response([call("a"), call("b", "read", '{"path":"README"}')]))
    assert [item.call_id for item in turn.tool_calls] == ["a", "b"]
    assert turn.tool_calls[1].arguments == {"path": "README"}


@pytest.mark.parametrize("arguments", ['{"x":', '[]', '"text"', 'null'])
def test_bad_or_non_object_arguments_fail_closed(arguments: str) -> None:
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call("a", arguments=arguments)]))


def test_duplicate_call_ids_rejected() -> None:
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call("a"), call("a")]))


def test_finish_reason_conflict_rejected() -> None:
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call("a")], reason="stop"))


def test_tool_results_must_match_exact_ids() -> None:
    validate_tool_result_association(("a", "b"), ("b", "a"))
    with pytest.raises(ProviderProtocolError):
        validate_tool_result_association(("a", "b"), ("a",))

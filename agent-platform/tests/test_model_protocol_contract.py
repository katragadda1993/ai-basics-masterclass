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


@pytest.mark.parametrize("call_type", ["", "custom", "computer", None, 1])
def test_unknown_or_malformed_tool_call_type_is_rejected(call_type: object) -> None:
    raw = call("a")
    raw["type"] = call_type
    with pytest.raises(ProviderProtocolError, match="type"):
        normalize_chat_completion(response([raw]))


def test_tool_call_count_is_bounded_before_parsing() -> None:
    with pytest.raises(ProviderProtocolError, match="limit"):
        normalize_chat_completion(response([call(str(i)) for i in range(129)]))


def test_oversized_tool_arguments_rejected_before_json_parsing() -> None:
    encoded = '{"payload":"' + ("x" * (64 * 1024)) + '"}'
    with pytest.raises(ProviderProtocolError, match="byte limit"):
        normalize_chat_completion(response([call("a", arguments=encoded)]))


def test_deeply_nested_tool_arguments_rejected() -> None:
    encoded = '{"x":' * 34 + '0' + '}' * 34
    with pytest.raises(ProviderProtocolError, match="nesting limit"):
        normalize_chat_completion(response([call("a", arguments=encoded)]))


def test_tool_result_duplicate_ids_rejected() -> None:
    with pytest.raises(ProviderProtocolError, match="not unique"):
        validate_tool_result_association(("a", "b"), ("a", "a"))


def test_oversized_tool_call_id_rejected() -> None:
    with pytest.raises(ProviderProtocolError, match="oversized"):
        normalize_chat_completion(response([call("x" * 257)]))


@pytest.mark.parametrize(
    "arguments",
    ['{"path":"safe","path":"../../outside"}', '{"value":NaN}', '{"value":Infinity}', '{"value":-Infinity}'],
)
def test_ambiguous_or_nonstandard_json_arguments_are_rejected(arguments: str) -> None:
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call("a", arguments=arguments)]))


@pytest.mark.parametrize("name", ["bad\nname", "bad\rname", "bad\x00name", "x" * 257])
def test_control_or_oversized_tool_names_are_rejected(name: str) -> None:
    with pytest.raises(ProviderProtocolError, match="name/arguments"):
        normalize_chat_completion(response([call("a", name=name)]))


def test_tool_name_with_del_is_rejected() -> None:
    with pytest.raises(ProviderProtocolError, match="name/arguments"):
        normalize_chat_completion(response([call("a", name="lookup\x7f")]))

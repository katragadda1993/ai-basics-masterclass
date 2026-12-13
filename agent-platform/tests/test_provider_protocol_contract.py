from __future__ import annotations

import pytest

from agent_platform.models.protocol_contract import (
    ProviderProtocolError,
    parse_tool_calls,
    validate_tool_result_association,
)


def response(calls: list[dict[str, object]]) -> dict[str, object]:
    return {"choices": [{"message": {"role": "assistant", "tool_calls": calls}}]}


def call(call_id: str, name: str, arguments: str) -> dict[str, object]:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


def test_multiple_calls_preserve_ids_and_parse_object_arguments() -> None:
    parsed = parse_tool_calls(response([call("c1", "read_file", '{"path":"a"}'),
                                        call("c2", "list_files", '{"root":"."}')]))
    assert [(item.call_id, item.name) for item in parsed] == [
        ("c1", "read_file"), ("c2", "list_files")
    ]
    assert parsed[0].arguments == {"path": "a"}


@pytest.mark.parametrize("calls", [
    [call("same", "a", "{}"), call("same", "b", "{}")],
    [call("", "a", "{}")],
    [call("c1", "a", '{"x":')],
    [call("c1", "a", '[]')],
    [call("c1", "", "{}")],
])
def test_malformed_or_ambiguous_calls_fail_closed(calls: list[dict[str, object]]) -> None:
    with pytest.raises(ProviderProtocolError):
        parse_tool_calls(response(calls))


def test_tool_results_must_match_call_ids_exactly() -> None:
    parsed = parse_tool_calls(response([call("c1", "a", "{}"), call("c2", "b", "{}")]))
    validate_tool_result_association(parsed, [
        {"tool_call_id": "c2"}, {"tool_call_id": "c1"}
    ])
    with pytest.raises(ProviderProtocolError):
        validate_tool_result_association(parsed, [{"tool_call_id": "c1"}])
    with pytest.raises(ProviderProtocolError):
        validate_tool_result_association(parsed, [
            {"tool_call_id": "c1"}, {"tool_call_id": "c1"}
        ])

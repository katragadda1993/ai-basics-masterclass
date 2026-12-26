import pytest

from agent_platform.provider_contracts import (
    NormalizedToolCall, ProviderProtocolError, associate_tool_results,
    normalize_chat_completion,
)


def response(calls, finish="tool_calls"):
    return {"choices": [{"message": {"role": "assistant", "content": None,
             "tool_calls": calls}, "finish_reason": finish}]}


def call(call_id="call-1", name="lookup", arguments='{"key":"value"}'):
    return {"id": call_id, "type": "function",
            "function": {"name": name, "arguments": arguments}}


def test_normalizes_multiple_calls_and_preserves_ids():
    turn = normalize_chat_completion(response([call(), call("call-2", "read", "{}")]))
    assert [item.call_id for item in turn.tool_calls] == ["call-1", "call-2"]
    assert turn.tool_calls[0].arguments == {"key": "value"}


@pytest.mark.parametrize("arguments", ["{", "[]", "null", "42", '"text"'])
def test_rejects_malformed_or_non_object_arguments(arguments):
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call(arguments=arguments)]))


def test_rejects_duplicate_ids_and_wrong_finish_reason():
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call(), call()]))
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call()], finish="stop"))


def test_requires_single_choice_and_assistant_message():
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion({"choices": []})
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion({"choices": [{"message": {"role": "user"}}]})


def test_tool_results_are_associated_by_id_not_position():
    turn = normalize_chat_completion(response([call(), call("call-2", "read", "{}")]))
    results = associate_tool_results(turn.tool_calls, [
        {"tool_call_id": "call-2", "content": "second"},
        {"tool_call_id": "call-1", "content": "first"},
    ])
    assert [(r.call_id, r.content) for r in results] == [
        ("call-1", "first"), ("call-2", "second")
    ]


@pytest.mark.parametrize("results", [
    [{"tool_call_id": "unknown", "content": "x"}],
    [{"tool_call_id": "call-1", "content": "x"}],
    [{"tool_call_id": "call-1", "content": "x"},
     {"tool_call_id": "call-1", "content": "y"}],
])
def test_rejects_missing_foreign_or_duplicate_tool_results(results):
    turn = normalize_chat_completion(response([call(), call("call-2", "read", "{}")]))
    with pytest.raises(ProviderProtocolError):
        associate_tool_results(turn.tool_calls, results)


@pytest.mark.parametrize("call_id", [None, "", [], {}, 7, True])
def test_rejects_malformed_tool_result_ids_as_protocol_errors(call_id):
    turn = normalize_chat_completion(response([call()]))
    with pytest.raises(ProviderProtocolError, match="call ID"):
        associate_tool_results(turn.tool_calls, [
            {"tool_call_id": call_id, "content": "untrusted result"},
        ])


@pytest.mark.parametrize("call_id", [None, "", [], {}, 7, True])
def test_rejects_malformed_normalized_call_ids_as_protocol_errors(call_id):
    malformed = (NormalizedToolCall(call_id, "lookup", {}),)
    with pytest.raises(ProviderProtocolError, match="call ID"):
        associate_tool_results(malformed, [])


def test_rejects_non_list_tool_results_as_protocol_error():
    turn = normalize_chat_completion(response([call()]))
    with pytest.raises(ProviderProtocolError, match="tool results must be a list"):
        associate_tool_results(turn.tool_calls, ())

from agent_platform.provider_contracts import assemble_chat_completion_stream


def stream_chunk(delta, finish=None):
    return {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


def test_stream_assembles_fragmented_multiple_tool_calls_and_content():
    turn = assemble_chat_completion_stream([
        stream_chunk({"role": "assistant", "content": "Working ", "tool_calls": [
            {"index": 1, "id": "call-b", "type": "function",
             "function": {"name": "read", "arguments": "{\"path\":"}},
            {"index": 0, "id": "call-a", "type": "function",
             "function": {"name": "lookup", "arguments": "{\"q\":"}},
        ]}),
        stream_chunk({"content": "now", "tool_calls": [
            {"index": 0, "function": {"name": "", "arguments": "\"abc\"}"},
            {"index": 1, "function": {"name": "", "arguments": "\"file.txt\"}"},
        ]}),
        stream_chunk({}, finish="tool_calls"),
    ])
    assert turn.content == "Working now"
    assert [(call.call_id, call.name) for call in turn.tool_calls] == [
        ("call-a", "lookup"), ("call-b", "read")
    ]
    assert turn.tool_calls[0].arguments == {"q": "abc"}
    assert turn.tool_calls[1].arguments == {"path": "file.txt"}


@pytest.mark.parametrize("chunks", [
    [],
    [stream_chunk({"role": "assistant"})],
    [stream_chunk({}, finish="stop"), stream_chunk({"content": "late"})],
    [{"choices": [{"index": 1, "delta": {}, "finish_reason": "stop"}]}],
])
def test_stream_rejects_incomplete_or_invalid_sequences(chunks):
    with pytest.raises(ProviderProtocolError):
        assemble_chat_completion_stream(chunks)


def test_stream_rejects_changed_call_id_and_truncated_arguments():
    with pytest.raises(ProviderProtocolError, match="ID changed"):
        assemble_chat_completion_stream([
            stream_chunk({"tool_calls": [{"index": 0, "id": "call-a",
                "type": "function", "function": {"name": "lookup", "arguments": "{\"q\":"}}]}),
            stream_chunk({"tool_calls": [{"index": 0, "id": "call-b",
                "function": {"arguments": "\"x\"}"}}]}, finish="tool_calls"),
        ])
    with pytest.raises(ProviderProtocolError, match="malformed or truncated"):
        assemble_chat_completion_stream([
            stream_chunk({"tool_calls": [{"index": 0, "id": "call-a",
                "type": "function", "function": {"name": "lookup", "arguments": "{"}}]}),
            stream_chunk({}, finish="tool_calls"),
        ])


def test_stream_enforces_chunk_content_and_argument_budgets():
    with pytest.raises(ValueError, match="max_chunks"):
        assemble_chat_completion_stream([stream_chunk({}, finish="stop")], max_chunks=0)
    with pytest.raises(ProviderProtocolError, match="content limit"):
        assemble_chat_completion_stream([
            stream_chunk({"content": "long"}, finish="stop")
        ], max_content_chars=2)
    with pytest.raises(ProviderProtocolError, match="argument limit"):
        assemble_chat_completion_stream([
            stream_chunk({"tool_calls": [{"index": 0, "id": "call-a",
                "type": "function", "function": {"name": "lookup", "arguments": "{}"}}]},
                finish="tool_calls")
        ], max_argument_chars=1)



def test_stream_enforces_tool_call_count_budget():
    chunks = [stream_chunk({"tool_calls": [
        {"index": index, "id": f"call-{index}", "type": "function",
         "function": {"name": "lookup", "arguments": "{}"}}
        for index in range(3)
    ]}, finish="tool_calls")]
    with pytest.raises(ProviderProtocolError, match="tool call count limit"):
        assemble_chat_completion_stream(chunks, max_tool_calls=2)




@pytest.mark.parametrize("arguments", [
    '{"role":"reader","role":"admin"}',
    '{"value":NaN}',
    '{"value":Infinity}',
])
def test_rejects_ambiguous_or_nonstandard_json_arguments(arguments):
    with pytest.raises(ProviderProtocolError):
        normalize_chat_completion(response([call(arguments=arguments)]))


def test_non_streaming_tool_arguments_have_resource_bounds():
    with pytest.raises(ProviderProtocolError, match="argument limit"):
        normalize_chat_completion(response([call(arguments='{"value":"too long"}')]),
                                  max_argument_chars=8)
    with pytest.raises(ProviderProtocolError, match="tool call count"):
        normalize_chat_completion(response([call(), call("call-2")]),
                                  max_tool_calls=1)


@pytest.mark.parametrize("limit_name", ["max_argument_chars", "max_tool_calls"])
def test_non_streaming_limits_must_be_positive_integers(limit_name):
    with pytest.raises(ValueError, match=limit_name):
        normalize_chat_completion(response([]), **{limit_name: 0})


from agent_platform.provider_contracts import normalize_responses_api


def responses(output, status="completed"):
    return {"status": status, "output": output}


def test_responses_api_normalizes_text_and_multiple_function_calls():
    turn = normalize_responses_api(responses([
        {"type": "message", "role": "assistant", "status": "completed",
         "content": [{"type": "output_text", "text": "I will inspect this."}]},
        {"type": "function_call", "status": "completed", "call_id": "fc_1",
         "name": "read_file", "arguments": '{"path":"README.md"}'},
        {"type": "function_call", "status": "completed", "call_id": "fc_2",
         "name": "list_files", "arguments": '{}'},
    ]))
    assert turn.content == "I will inspect this."
    assert turn.finish_reason == "tool_calls"
    assert [(c.call_id, c.name) for c in turn.tool_calls] == [
        ("fc_1", "read_file"), ("fc_2", "list_files")
    ]
    assert turn.tool_calls[0].arguments == {"path": "README.md"}


@pytest.mark.parametrize("output", [
    [{"type": "function_call", "call_id": "fc_1", "name": "read", "arguments": "{"}],
    [{"type": "function_call", "call_id": "fc_1", "name": "read",
      "arguments": '{"x":1,"x":2}'}],
    [{"type": "function_call", "call_id": "fc_1", "name": "read",
      "arguments": '{"x":NaN}'}],
    [{"type": "function_call", "call_id": "fc_1", "name": "read", "arguments": "[]"}],
])
def test_responses_api_rejects_malformed_or_ambiguous_arguments(output):
    with pytest.raises(ProviderProtocolError):
        normalize_responses_api(responses(output))


def test_responses_api_rejects_incomplete_response_and_duplicate_call_ids():
    with pytest.raises(ProviderProtocolError, match="not completed"):
        normalize_responses_api(responses([], status="in_progress"))
    item = {"type": "function_call", "call_id": "fc_1", "name": "read", "arguments": "{}"}
    with pytest.raises(ProviderProtocolError, match="duplicated"):
        normalize_responses_api(responses([item, item]))


def test_responses_api_enforces_argument_and_call_count_limits():
    item = {"type": "function_call", "call_id": "fc_1", "name": "read",
            "arguments": '{"path":"large"}'}
    with pytest.raises(ProviderProtocolError, match="argument limit"):
        normalize_responses_api(responses([item]), max_argument_chars=2)
    with pytest.raises(ProviderProtocolError, match="call count"):
        normalize_responses_api(responses([
            item, {**item, "call_id": "fc_2"}
        ]), max_tool_calls=1)


from agent_platform.provider_contracts import assemble_responses_stream


def test_responses_stream_assembles_text_and_multiple_tool_calls():
    final = responses([
        {"type": "message", "role": "assistant", "status": "completed",
         "content": [{"type": "output_text", "text": "Inspecting files."}]},
        {"type": "function_call", "status": "completed", "call_id": "fc_a",
         "name": "read_file", "arguments": '{"path":"README.md"}'},
        {"type": "function_call", "status": "completed", "call_id": "fc_b",
         "name": "list_files", "arguments": '{}'},
    ])
    turn = assemble_responses_stream([
        {"type": "response.created"},
        {"type": "response.output_text.delta", "output_index": 0,
         "content_index": 0, "delta": "Inspecting "},
        {"type": "response.output_text.delta", "output_index": 0,
         "content_index": 0, "delta": "files."},
        {"type": "response.function_call_arguments.delta", "output_index": 1,
         "delta": '{"path":'},
        {"type": "response.function_call_arguments.delta", "output_index": 1,
         "delta": '"README.md"}'},
        {"type": "response.function_call_arguments.delta", "output_index": 2,
         "delta": '{}'},
        {"type": "response.completed", "response": final},
    ])
    assert turn.content == "Inspecting files."
    assert [(call.call_id, call.name) for call in turn.tool_calls] == [
        ("fc_a", "read_file"), ("fc_b", "list_files")
    ]


def test_responses_stream_rejects_mismatched_or_missing_deltas():
    final = responses([
        {"type": "function_call", "status": "completed", "call_id": "fc_a",
         "name": "read_file", "arguments": '{"path":"README.md"}'},
    ])
    with pytest.raises(ProviderProtocolError, match="do not match"):
        assemble_responses_stream([
            {"type": "response.function_call_arguments.delta", "output_index": 0,
             "delta": '{"path":"wrong"}'},
            {"type": "response.completed", "response": final},
        ])
    with pytest.raises(ProviderProtocolError, match="before response.completed"):
        assemble_responses_stream([{"type": "response.created"}])


def test_responses_stream_rejects_failure_unknown_and_post_terminal_events():
    with pytest.raises(ProviderProtocolError, match="terminated"):
        assemble_responses_stream([{"type": "response.failed"}])
    with pytest.raises(ProviderProtocolError, match="unsupported"):
        assemble_responses_stream([{"type": "response.unknown"}])
    with pytest.raises(ProviderProtocolError, match="after terminal"):
        assemble_responses_stream([
            {"type": "response.completed", "response": responses([])},
            {"type": "response.created"},
        ])


def test_responses_stream_enforces_event_and_argument_budgets():
    with pytest.raises(ValueError, match="max_events"):
        assemble_responses_stream([], max_events=0)
    with pytest.raises(ProviderProtocolError, match="event limit"):
        assemble_responses_stream([
            {"type": "response.created"}, {"type": "response.created"}
        ], max_events=1)
    with pytest.raises(ProviderProtocolError, match="argument limit"):
        assemble_responses_stream([
            {"type": "response.function_call_arguments.delta",
             "output_index": 0, "delta": "12345"},
            {"type": "response.completed", "response": responses([])},
        ], max_argument_chars=4)


@pytest.mark.parametrize("events, message", [
    (
        [
            {"type": "response.function_call_arguments.delta", "output_index": 4,
             "delta": "{}"},
            {"type": "response.completed", "response": responses([])},
        ],
        "unknown output item",
    ),
    (
        [
            {"type": "response.output_text.delta", "output_index": 2,
             "content_index": 0, "delta": "orphan"},
            {"type": "response.completed", "response": responses([])},
        ],
        "unknown output item",
    ),
    (
        [
            {"type": "response.function_call_arguments.delta", "output_index": 0,
             "delta": "{}"},
            {"type": "response.completed", "response": responses([
                {"type": "message", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": "{}"}]},
            ])},
        ],
        "non-function output item",
    ),
    (
        [
            {"type": "response.output_text.delta", "output_index": 0,
             "content_index": 1, "delta": "orphan"},
            {"type": "response.completed", "response": responses([
                {"type": "message", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": "valid"}]},
            ])},
        ],
        "unknown content part",
    ),
])
def test_responses_stream_rejects_orphaned_or_wrong_kind_deltas(events, message):
    with pytest.raises(ProviderProtocolError, match=message):
        assemble_responses_stream(events)


def test_tool_result_payloads_are_bounded_before_context_reuse():
    turn = normalize_chat_completion(response([call()]))
    oversized = [{"tool_call_id": "call-1", "content": "x" * 5}]
    with pytest.raises(ProviderProtocolError, match="content limit"):
        associate_tool_results(turn.tool_calls, oversized, max_result_chars=4)


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "10"])
def test_tool_result_limit_must_be_positive_integer(limit):
    turn = normalize_chat_completion(response([call()]))
    with pytest.raises(ValueError, match="max_result_chars"):
        associate_tool_results(
            turn.tool_calls,
            [{"tool_call_id": "call-1", "content": "ok"}],
            max_result_chars=limit,
        )

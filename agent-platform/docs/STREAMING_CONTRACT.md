# Streaming contract

The `ChatStreamAssembler` is a pure parser for already-decoded, single-choice
Chat-Completions-style SSE JSON events. It assembles interleaved tool-call fragments
by provider call index, preserves IDs, bounds event/content/argument accumulation,
and delegates final JSON-object validation to a fail-closed finalization step.

It does **not** implement SSE framing, network transport, Responses API events,
provider capability discovery, cancellation, or tool execution. An adapter must
probe/declare the endpoint protocol and feed only decoded events. A truncated stream
must be treated as an incomplete assistant turn: do not dispatch partial tool calls
or retry a possibly side-effecting call automatically.

Run focused tests:

    pytest tests/test_model_stream_contract.py tests/test_model_protocol_contract.py -v

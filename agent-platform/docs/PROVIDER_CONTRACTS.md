# Provider protocol contract and diagnostic traces

The provider boundary now has a strict normalized tool-call parser in
`src/agent_platform/models/protocol_contract.py`. Provider-specific adapters must map
their response into the normalized Chat Completions shape and pass this validator before
orchestration can dispatch a tool.

## Enforced invariants

- Exactly one normalized choice is accepted per parser call.
- Tool call IDs are required and unique within the assistant response.
- Function names are bounded; arguments must be bounded JSON strings decoding to objects.
- Malformed/truncated JSON, arrays/scalars, duplicate IDs and missing fields fail closed.
- After execution, result IDs must match the outstanding call IDs exactly, without duplicates
  or orphaned results. Result ordering may differ because IDs provide association.

This is a validation boundary, not a provider adapter. Responses API, Ollama-native and
other provider formats still require dedicated normalization and contract fixtures.
Streaming assembly, finish-reason semantics, parallel-call execution policy, cancellation,
and continuation after tool results are not implemented by this slice.

## Diagnostic trace schema

`models/traces.py` defines an immutable allowlisted record with UUID correlation IDs,
stage/status, bounded duration, optional provider/model/protocol labels, stable failure
category, tool name, token counts and cache-hit metadata. It intentionally has no fields
for prompts, headers, credentials, raw tool arguments or raw response bodies. The schema
is not yet connected to persistent task runs or a trace viewer.

## Tests

```bash
cd agent-platform
python -m pytest tests/test_provider_protocol_contract.py tests/test_diagnostic_traces.py -v
```

The tests are committed but have not been executed in this repository-only session.


## Normalized streaming assembler

`models/streaming.py` assembles provider-normalized Chat Completions chunks. It handles
interleaved tool-call fragments by index, fragmented IDs/names/JSON arguments, content
deltas and usage-only chunks. It requires one normalized choice and a terminal finish
reason before exposing calls. Truncation/content-filter finishes, incomplete JSON, calls
with a non-tool finish reason, post-terminal chunks and configured size/count overruns
fail closed.

This remains a normalized adapter contract, not a native provider implementation. Each
provider adapter must translate its own streaming protocol into this shape. The assembler
does not execute tools, retry requests, or infer that a timed-out provider stopped. Callers
must preserve the assembled call IDs through execution and validate exact tool-result
association using `validate_tool_result_association`.

Focused tests:

```bash
python -m pytest tests/test_provider_protocol_contract.py tests/test_provider_streaming.py tests/test_diagnostic_traces.py -v
```


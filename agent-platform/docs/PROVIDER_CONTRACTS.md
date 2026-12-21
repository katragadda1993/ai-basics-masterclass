# Provider response contracts

The first executable normalization contract covers Chat Completions assistant tool calls.
It accepts exactly one choice, validates assistant role, preserves tool-call IDs,
requires JSON-object arguments, and rejects ambiguous finish reasons. Tool results
are associated by exact ID, never array position.

This module does not execute tools or infer provider capabilities. Responses API completed-turn normalization and bounded decoded-event stream assembly are implemented as separate contracts.
Malformed/truncated arguments fail closed before the dispatch/approval layer.

Run from `agent-platform/`:

```bash
python -m pytest tests/test_provider_contracts.py -q
```

## Bounded streaming tool-call assembly (experimental)

`assemble_chat_completion_stream(...)` consumes already-decoded Chat Completions stream chunks and assembles fragmented content and multiple tool calls by their stable numeric indices. It enforces chunk-count, content-size, per-call argument-size and total tool-call-count budgets, rejects changed/duplicate IDs and malformed or truncated JSON, and requires a terminal finish reason. The assembled result is passed through the same strict non-streaming normalizer before it can reach any dispatcher.

This is not an SSE parser and does not establish provider capability by itself. The HTTP/SSE adapter must decode framing, impose its own byte/time budgets and then pass bounded JSON chunks to this function. Tool execution remains behind the independent schema, grant and approval gate.

Tests are authored in `tests/test_provider_contracts.py`; they have not been executed in this connector-only session. Run:

`python -m pytest tests/test_provider_contracts.py -q`


## Responses API streaming assembly (experimental)

`assemble_responses_stream(...)` consumes already-decoded Responses API SSE event objects. It bounds event count, aggregate text, per-call arguments and aggregate arguments; it requires a `response.completed` envelope and normalizes that authoritative completed response through `normalize_responses_api(...)`. Collected text and function-argument deltas must match the corresponding completed output items exactly. Failed, incomplete, unknown, post-terminal and mismatched streams fail closed.

This function is not an SSE framing/network client. The transport must enforce byte and wall-clock deadlines, decode event framing, and pass the bounded events here. It does not invoke tools; dispatch remains behind schema validation, operator grants, approval and audit controls.

Focused tests are authored but not executed in the connector environment:

`python -m pytest tests/test_provider_contracts.py -q`


## Reverse validation of Responses stream fragments

The assembler also validates every observed delta in the reverse direction against the completed output: text deltas must target an existing assistant message's `output_text` part, and argument deltas must target an existing function-call item. Orphaned output/content indices and deltas attached to the wrong output item type are rejected rather than ignored. Regression cases cover each mismatch. These remain decoded-event contract tests; transport framing and runtime verification are separate release gates.

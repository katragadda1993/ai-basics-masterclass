# Provider response contracts

The first executable normalization contract covers Chat Completions assistant tool calls.
It accepts exactly one choice, validates assistant role, preserves tool-call IDs,
requires JSON-object arguments, and rejects ambiguous finish reasons. Tool results
are associated by exact ID, never array position.

This module does not execute tools, infer provider capabilities, parse Responses API
events, or assemble streaming deltas. Those are separate adapters and remain planned.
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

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

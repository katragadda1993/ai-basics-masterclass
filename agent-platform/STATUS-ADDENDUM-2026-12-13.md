# Product status addendum — 2026-12-13 (streaming contract)

This addendum supplements STATUS.md without rewriting the existing product history.

| Capability | Status | Evidence / limitation |
|---|---|---|
| Chat Completions streaming delta assembler | Implemented; runtime verification pending | Bounded content/tool-call fragment assembly, deterministic index ordering, finish-reason checks and strict JSON-object arguments |
| Streaming negative-path contract tests | Added; not executed | Truncation, duplicate IDs, scalar arguments, size limit, post-finish chunks and invalid finish-reason/tool-call combination |
| Provider streaming support | Unknown per provider/model | The assembler is protocol infrastructure only; it does not prove that Ollama, a gateway or any commercial provider supports the exact streaming contract |
| Streamed tool execution | Planned | Completed calls must pass the same schema/grant/approval boundary as non-streaming calls; no direct dispatch is implemented here |

## Session record

- Inspected current model capability records, diagnostic taxonomy, MCP approval host/store, lifecycle UI and both benchmark specifications before implementation.
- Added `src/agent_platform/models/streaming.py`, a bounded assembler for OpenAI Chat Completions-shaped chunks. It handles fragmented assistant content and multiple tool-call IDs/names/argument strings, then returns calls in stable index order.
- Added `tests/test_model_streaming.py` with positive and negative contract cases and `docs/MODEL_STREAMING.md`.
- Commits:
  - `42761909cfc616953af345c9b657d8b7e535fb5c` — assembler
  - `26bb8a705eea0f18bc74a3254137d1f955a2af14` — tests
  - `b9a6d07a4538d05724956da7162a0705beacddd8` — documentation
- Verification: repository writes succeeded. Python tests, Ruff, mypy, security scans, dependency audit and app smoke test were not run because this session has GitHub connector access but no local checkout/runtime. No test pass is claimed.
- Benchmark impact: not measured. This fills one protocol-contract gap; it does not establish provider compatibility, task success or token savings.
- Security invariant: assembled tool calls are data only. No dispatch is performed; downstream invocation must use MCP/native schema validation, local grants and explicit approval.
- Remaining risks: this assembler intentionally accepts exactly one choice per chunk and OpenAI-shaped tool-call deltas. Provider-specific event formats require dedicated adapters. Streamed tool execution, cancellation, continuation after tool results and provider live probes remain outstanding.
- No GitHub MCP server credentials were configured, no external calls were made, and no hosted CI was added.

## Design alternatives and failure analysis

1. Parse each provider stream directly inside the agent loop: rejected because it duplicates protocol parsing and makes tool-call IDs inconsistent across adapters.
2. Normalize streaming deltas to a bounded internal representation (selected): centralizes fragment assembly and ensures malformed/truncated JSON fails before tool policy is reached.
3. Buffer raw events and ask the model to repair incomplete tool arguments: rejected because a truncated or malformed call must never be guessed into an executable action.

A stream that terminates early, exceeds the configured byte budget, emits duplicate IDs, mismatched finish reasons or non-object arguments fails closed. A transport timeout must not synthesize a successful finish event. A later orchestration layer must also bind every tool result to the exact original tool-call ID and continue only from the persisted run state.

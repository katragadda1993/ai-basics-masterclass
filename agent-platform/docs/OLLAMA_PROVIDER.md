# Local Ollama provider

The provider uses Ollama's native POST /api/chat API with stream=false for
ordinary calls and native NDJSON with stream=true for streaming.

## Security boundary

The default and only accepted endpoint policy is plain HTTP to a literal loopback
IP address. Hostnames (including localhost), remote endpoints, URL credentials,
query strings and fragments are rejected. Remote organizational and commercial
providers need separate explicitly configured adapters and outbound-data disclosure.

The adapter does not execute tools. Its normalized calls must be sent through the
existing schema/grant/approval/audit invocation gate. Ollama tool-call arguments
are objects; the adapter serializes them into the strict provider-neutral
Chat Completions contract. Synthetic call IDs are stable only within one response.

## Bounded NDJSON streaming

agent_platform.ollama_streaming.stream_chat consumes Ollama's native newline-
delimited JSON response and returns a normalized assistant turn. It reads byte
chunks and splits records incrementally, enforcing the line budget before an
unterminated record can grow without bound. It also enforces total-stream and
record-count limits, rejects malformed UTF-8/JSON and incomplete streams, and
sanitizes HTTP failures. It buffers a bounded complete turn; incremental UI
delivery and tool-result continuation are not yet wired.

Run focused mocked tests with: pytest -q tests/test_ollama_provider.py tests/test_ollama_streaming.py

Runtime execution and a live Ollama smoke test remain pending.

Official references:
- https://docs.ollama.com/api/chat
- https://docs.ollama.com/capabilities/streaming


## Non-streaming completion validation

The `/api/chat` adapter requests `stream=false` and accepts a response only when the JSON object contains `done: true`. Missing, false, or non-boolean completion markers are treated as incomplete protocol responses; partial assistant content is never normalized as a completed turn. Mocked regression cases are in `tests/test_ollama_provider.py`.


## Local-only cloud routing guard

Ollama can route a `:cloud` model through the local Ollama API while performing inference remotely. Therefore, a loopback endpoint alone does not prove local inference. This adapter rejects model identifiers ending in `:cloud` before making a request. Use a separately configured hybrid/cloud provider with explicit outbound-data disclosure when remote inference is intended. See the [Ollama API introduction](https://github.com/ollama/ollama/blob/main/docs/api/introduction.mdx) and [authentication documentation](https://github.com/ollama/ollama/blob/main/docs/api/authentication.mdx).

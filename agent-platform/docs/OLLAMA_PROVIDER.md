# Local Ollama provider

The first concrete provider adapter uses Ollama's native `POST /api/chat` API
with `stream: false`. It supports exact model IDs, ordinary messages, optional
tool schemas, strict tool-call normalization and sanitized transport errors.

## Security boundary

The default and only accepted endpoint policy is plain HTTP to a literal loopback
IP address. Hostnames (including `localhost`), remote endpoints, URL credentials,
query strings and fragments are rejected. This prevents this adapter from silently
becoming a cloud egress path. Remote organizational and commercial providers need
separate explicitly configured adapters and outbound-data disclosure.

The adapter does not execute tools. Its normalized calls must be sent through the
existing schema/grant/approval/audit invocation gate. Ollama tool-call arguments
are objects; this adapter serializes them into the strict provider-neutral
Chat Completions contract. Synthetic call IDs are stable only within one response
and must not be confused with provider-issued IDs.

## Example

```python
provider = OllamaChatProvider()
turn = await provider.chat(
    model="qwen3",
    messages=[{"role": "user", "content": "Summarize the repository."}],
)
```

Streaming assembly, Responses API support, active capability probes and a live
Ollama smoke test are not included in this slice. See the official API reference:
https://docs.ollama.com/api/chat


## Bounded NDJSON streaming

`agent_platform.ollama_streaming.stream_chat` consumes Ollama's native newline-delimited JSON stream and returns a normalized assistant turn. It enforces chunk, line-byte and total-byte limits, rejects malformed JSON and incomplete streams, and sanitizes HTTP failures. It does not execute tools or expose incremental UI events; normalized tool calls must still pass through the shared authorization gate.

Run focused mocked tests with `pytest -q tests/test_ollama_provider.py tests/test_ollama_streaming.py`. Runtime execution and a live Ollama smoke test remain pending.

Official references: https://docs.ollama.com/capabilities/streaming and https://docs.ollama.com/api/chat

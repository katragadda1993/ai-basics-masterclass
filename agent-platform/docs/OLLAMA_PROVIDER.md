# Local Ollama provider

The native provider supports Ollama `POST /api/chat` in both non-streaming and
bounded NDJSON streaming modes.

## Non-streaming

`OllamaChatProvider.chat(...)` supports exact model IDs, ordinary messages,
optional tool schemas, strict tool-call normalization and sanitized transport
errors.

## Streaming

`stream_chat(...)` in `agent_platform.ollama_streaming` consumes one JSON
object per non-empty line. It accumulates assistant content and native tool
calls, then normalizes the completed turn through the same provider-neutral
contract. It enforces configurable chunk, per-line byte and total byte limits.
Malformed JSON, malformed tool arguments, HTTP errors, timeouts and a stream
without a final `done: true` chunk fail closed.

This is streaming transport consumption, not incremental UI delivery: the
function returns after the complete turn has been assembled. It does not execute
tools or continue the model conversation after tool results.

## Security boundary

The endpoint policy is plain HTTP to a literal loopback IP address only.
Hostnames (including `localhost`), remote endpoints, URL credentials, query
strings and fragments are rejected. Remote organizational and commercial
providers need separate explicitly configured adapters and outbound-data
disclosure.

The adapter does not execute tools. Its normalized calls must be sent through
the existing schema/grant/approval/audit invocation gate. Ollama tool-call
arguments are objects; the adapter serializes them into the strict
provider-neutral Chat Completions contract. Synthetic call IDs are stable only
within one response and must not be confused with provider-issued IDs.

## Example

```python
turn = await stream_chat(
    config=OllamaConfig(),
    model="qwen3",
    messages=[{"role": "user", "content": "Summarize the repository."}],
)
```

Focused tests:

```bash
pytest -q tests/test_ollama_provider.py tests/test_ollama_streaming.py
```

Tests use HTTPX MockTransport and do not require Ollama. They have been authored
but not executed in this environment. A live Ollama smoke test is still pending.

Official references:
- https://docs.ollama.com/api/chat
- https://docs.ollama.com/capabilities/streaming
- https://docs.ollama.com/capabilities/tool-calling

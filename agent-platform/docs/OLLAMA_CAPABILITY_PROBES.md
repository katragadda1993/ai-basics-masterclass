# Ollama model capability evidence

`profile_from_ollama_show` converts the native Ollama `/api/show` response
into the platform's deterministic tri-state capability profile.

The adapter reports tool calling as supported or unsupported only when Ollama
returns an explicit `capabilities` list. If the list is absent, the feature
remains unknown. A model-declared `tools` capability is not proof that a full
agent tool loop is compatible: the provider contract suite must still verify
tool-call normalization, argument parsing, tool-result association and
continuation.

A single unambiguous positive `*.context_length` integer is accepted from
`model_info`. Missing values remain unknown; malformed or ambiguous values
are rejected. Streaming, structured outputs, cancellation, token accounting,
parallel tool calls and reasoning controls are never inferred from model
metadata and remain unknown.

This is a pure metadata adapter: it performs no network request and accepts no
prompt, repository content, credential or tool result. The caller is
responsible for obtaining `/api/show` data through the loopback-only Ollama
provider configuration. It does not claim that Ollama is reachable or that a
model has passed a live capability probe.

Focused tests:
```bash
pytest -q tests/test_ollama_capability_probe.py
```


## Loopback HTTP discovery

`fetch_ollama_capability_profile` fetches native `POST /api/show` metadata
without sending prompts, repository content, tool output or credentials. It
requires a literal loopback IP (for example `127.0.0.1`), rejects DNS names,
HTTPS endpoints, URL credentials, query strings, fragments and non-root paths,
disables environment proxy inheritance and redirects, bounds the request
deadline to 15 seconds, and caps decoded response bytes at 256 KiB.

This deliberately excludes remote Ollama endpoints and hostname-based
`localhost`: DNS rebinding and ambient proxy configuration are not acceptable
for a probe advertised as local-only. Configure a separate, explicitly
consented provider profile for remote inference; do not reuse this helper.

The HTTP adapter reports only metadata claims. It does not prove end-to-end
tool execution, parallel calls, structured output, streaming, cancellation or
token accounting. Those require independent protocol contract tests.

Focused tests:
```bash
pytest -q tests/test_ollama_capability_probe.py
```

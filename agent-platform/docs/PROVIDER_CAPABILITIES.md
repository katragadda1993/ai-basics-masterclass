## Provider capability profiles (2026-12-17)

```python
from agent_platform.provider_capabilities import profile_from_probe

profile = profile_from_probe(
    provider_id="ollama-local",
    model_id="exact-model-id",
    api_protocol="chat-completions",
    evidence={"tool_calling": True, "streaming": True},
)
print(profile.canonical())
```

Probe evidence is adapter-owned and must come from an actual contract probe or a
documented provider guarantee. Missing evidence remains `unknown`; do not infer
parallel calls, structured output, cancellation or token accounting from tool
calling support. Fingerprints are deterministic and suitable for cache invalidation.

This slice defines the shared profile contract only. It does not yet make live
network probes or claim compatibility with any provider. Local-only routing must
remain enforced by the gateway, not by this metadata object.


## Validation hardening (2026-12-18)

The profile rejects boolean/non-integer context and output limits (Python treats
`bool` as an `int` subclass), validates provider/model/protocol identifiers,
and models streaming transport separately from streaming tool-call deltas.
This distinction matters: a provider may stream text while buffering tool calls
until the final event. Contract tests must probe those behaviors independently.

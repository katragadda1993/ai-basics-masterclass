# Model capability profiles

## Contract

A model identifier and provider URL do not establish feature support. The `agent_platform.model_capabilities` module records a versioned profile for one exact provider/model/protocol tuple. Each capability is explicitly `supported`, `unsupported`, or `unknown`, with the evidence method retained. Unknown is fail-closed: callers must not enable tool calling, structured output, streaming, cancellation, or reasoning controls merely because a gateway claims OpenAI compatibility.

The initial capability set covers Chat Completions, Responses API, tool and parallel tool calls, structured outputs, streaming and tool deltas, reasoning controls, cancellation, token accounting, and error mapping. Context and output limits are model-specific values, not provider-wide assumptions.

## Probing

`probe_capabilities` accepts caller-owned asynchronous contract probes. Use synthetic requests and bounded responses only. Do not pass prompts, source files, tool arguments/results, or credentials to probes. Probe exceptions and timeouts produce `unknown`; cancellation propagates. Unexpected exceptions are isolated per capability, and exception messages are not persisted. Timeouts must be finite positive numbers.

A successful probe means only that the tested contract passed under that probe's exact configuration. It is not a claim of general provider compatibility.

Example:

```python
from agent_platform.model_capabilities import (
    Capability, ModelCapabilityProfile, probe_capabilities,
)

evidence = await probe_capabilities({
    Capability.TOOL_CALLING: synthetic_tool_call_round_trip,
    Capability.STREAMING: synthetic_stream_assembly,
})
profile = ModelCapabilityProfile(
    provider_id="local-gateway",
    model_id="exact-model-id",
    protocol="chat-completions",
    context_limit=32768,
    output_limit=4096,
    capabilities=evidence,
)
```

## Test

```bash
pytest -q tests/test_model_capabilities.py tests/test_provider_contracts.py
```

The probes in this module are orchestration primitives, not live network probes. No provider is contacted by importing the module or creating a profile. Live provider smoke tests must be explicitly initiated by the operator and must use synthetic payloads. Capability evidence should be invalidated when endpoint, model ID, protocol, adapter version, or relevant provider configuration changes.

## Design trade-off

Three approaches were considered: infer support from provider branding, maintain a manually curated static provider matrix, or run explicit contract probes. Brand inference is unsafe and is rejected. A static matrix is useful as a starting hint but goes stale across model revisions and gateway configurations. This implementation uses explicit per-profile evidence and leaves untested features unknown; a future UI may combine operator overrides with reproducible probe evidence, but must preserve provenance and never silently promote unknown.

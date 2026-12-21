# Active capability probe runner

`agent_platform.capability_probe.CapabilityProbeRunner` coordinates adapter-
supplied feature probes for one exact provider/model. It does not guess
capabilities from a successful connection or from an "OpenAI-compatible" label.

Each feature probe is isolated by a deadline and a concurrency semaphore.
Successful Boolean results map to supported/unsupported. Timeouts, exceptions
and non-Boolean results map to unknown. Exception messages are discarded because
provider SDKs can include credentials or request URLs. Task cancellation
propagates rather than being mislabeled as an unsupported feature.

The runner deliberately does not implement provider-specific probe requests.
An adapter must supply safe, synthetic probes for the features it can test;
probe requests must not contain repository contents or user prompts. Probe
results should be persisted with the exact model ID and profile fingerprint.
Run the focused contract tests:

```bash
pytest -q tests/test_capability_probe.py tests/test_provider_capabilities.py
```

This is probe orchestration, not a claim that any provider has been tested.

Runner configuration is fail-closed: concurrency must be an actual integer
(not a Boolean, float, or numeric string) in the supported range. Deadlines must
be numeric, non-Boolean values in the supported range; NaN and infinity are
rejected. This avoids silently coercing malformed operator configuration into
runtime semaphore or timeout behavior.

## Probe registration is strict

Probe names must exactly match the canonical capability vocabulary in
`provider_capabilities.SUPPORTED_FEATURES`. Unknown names and non-callable
probe entries are rejected before any probe starts. This avoids a typo such as
`tool_callng` appearing in observations while silently disappearing from the
persisted capability profile as `unknown`. Adapters should register only
features they can actively test; unprobed features remain unknown.

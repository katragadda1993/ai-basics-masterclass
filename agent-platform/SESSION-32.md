# Development session 32 — bounded provider capability probes

## Shipped

Added `agent_platform.capability_probe.CapabilityProbeRunner`, a small async coordinator for adapter-supplied probes against one exact provider/model.

- Runs independent feature probes with a configurable concurrency cap and per-probe deadline.
- Converts explicit Boolean evidence to supported/unsupported; missing, exception, timeout and non-Boolean results remain unknown.
- Propagates caller cancellation rather than misclassifying it as unsupported.
- Discards exception messages to avoid leaking provider URLs, headers or credentials.
- Produces a deterministic capability profile through the existing tri-state profile contract.
- Keeps probe callbacks separate from provider adapters: no provider is claimed compatible until its adapter supplies and runs real probes.

## Alternatives considered

- Infer capabilities from provider name or API compatibility label — rejected because providers implement different subsets.
- Run one large all-features probe — rejected because one unsupported feature would hide evidence for independent features.
- Run bounded, isolated feature probes — selected because failures remain local, deadlines are explicit and concurrency is controlled.

## Changed paths

- `agent-platform/agent_platform/capability_probe.py`
- `agent-platform/tests/test_capability_probe.py`
- `agent-platform/docs/CAPABILITY_PROBES.md`
- `agent-platform/README.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`
- `agent-platform/STATUS.md`

## Commits

- `2a5bc6e87d0322147ea0334a3ceea8f36979251c` — probe runner
- `ee6f2434dae9d1228dcff746ccb040fb48c0b36c` — async/failure/cancellation tests
- `ba6487dbb910c6db3db3369b170264985d9c90c1` — probe contract documentation

## Quality gate

GitHub repository reads/writes and source read-back are available. Local pytest, Ruff, mypy, installation, and live provider probes were not available through the connected repository environment. Tests are authored, not executed; no pass count is claimed.

## Benchmark impact

The profile runner creates a deterministic way to capture evidence before comparing providers. No provider capability, task-success, latency, token-cost or model-ranking result is claimed. The existing fixed general and Linux kernel benchmark manifests remain unchanged.

## Remaining risks

- No concrete Ollama, vLLM, llama.cpp or cloud-provider probe adapter is wired.
- The runner does not itself make network requests; adapter callbacks must be synthetic, bounded and credential-safe.
- Model gateway and agent orchestration remain unimplemented.
- MCP remote DNS pinning and complete 2026-07-28 lifecycle integration remain security priorities.
- No full MCP GitHub server interoperability acceptance run or application UI exists.

## Next milestone

Implement a mock provider adapter contract that exercises streaming assembly through the same secure dispatch boundary, then add one concrete local provider adapter with opt-in smoke tests. In parallel, continue DNS-pinning remediation for remote MCP transports.

No hosted CI added. Existing curriculum and `workflow-platform/` prototype untouched. No production-readiness claim.

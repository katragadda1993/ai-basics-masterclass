# Evaluation suites

## Linux kernel and driver benchmark v1

The fixed task specification is in [linux_kernel_driver_v1.json](linux_kernel_driver_v1.json).

- Source snapshot: Linux stable v6.18.68, commit `a3c82e3f4eda6662daba4bc5b67b4078cc76aa60`.
- Ten predeclared task categories: probe/remove lifecycle, call-graph navigation, resource cleanup, locking/concurrency, interrupt handling, DMA API correctness, error paths, patch review, KUnit test generation, and build/debug diagnosis.
- Functional correctness and regression-free validation carry 60% of the score.
- Three repeated runs are required for stochastic variance; compare models only on the same snapshot, fixtures, permissions and validation environment.
- Workspace changes remain local until explicit human approval. Task execution has no network access and no external side effects.
- The manifest is a specification, not executable fixtures or a benchmark result. No baseline scores have been claimed.

### Run metadata

Every run must record exact provider/model identifiers, capability fingerprint, harness/prompt version, commit and fixture digest, permissions, MCP catalog fingerprint, latency, token/cost data where available, tool calls, interventions, validation exit codes, score and sanitized trace reference.

### Limitations

The current artifact defines tasks and objective pass criteria. Synthetic bug fixtures, executable validators, runner integration and baseline measurements remain planned. Do not treat the task descriptions as completed test cases.

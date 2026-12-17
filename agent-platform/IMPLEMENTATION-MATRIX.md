# Implementation matrix

Status meanings: **implemented** means source exists; **tested** means tests have actually run in a supported environment; **experimental** means partial behavior without release guarantees; **planned** means not implemented.

| Capability | Status | Evidence / limitation |
|---|---|---|
| Python package metadata | implemented | `pyproject.toml`; direct versions pinned; no transitive lockfile yet |
| MCP stdio subprocess client | experimental | Official Python SDK adapter; allowlisted command, bounded argv, timeout and workspace cwd containment; not runtime-tested |
| MCP server lifecycle registry | experimental | Injectable policy-enforcing connection factory; register/connect/disconnect/enable/disable, per-server locking, catalog discovery, factory-failure state recovery and exception-aware transport cleanup; no durable config store or reconnect supervisor; tests authored, not executed |
| Privacy-safe diagnostic trace schema | implemented | `diagnostics.py`: stable failure taxonomy, bounded metadata and credential redaction; tests authored, not executed |
| MCP catalog cache | implemented | Deterministic digest; schema alias normalization; operator risk labels included in cache identity |
| MCP dispatch audit outage semantics | implemented | Preserves already-determined result/error when post-outcome audit callback fails; emits RuntimeWarning; not durable transactional audit |
| MCP JSON Schema validation | implemented | Validation before dispatch; requires `jsonschema` |
| MCP read/write grants | experimental | Exact server/tool/risk grants; default risk is write; operator configuration required |
| Durable approvals | experimental | SQLite WAL, argument-bound, expiring, single-use tickets |
| Credential-free GitHub-shaped MCP fixture | implemented | Local fixture only; not official GitHub integration |
| Transport-neutral MCP connection contracts | implemented | Runtime-checkable structural interfaces; registry typed against injected factory/manager/connection; in-memory contract test authored, not executed |\n| MCP Streamable HTTP / OAuth | planned | Not implemented; protocol seam only, SDK v1 remains pinned |
| Resource/prompt listing, pagination, progress and reconnect supervisor | planned | Not implemented |
| Authenticated approval inbox / CSRF | planned | Not implemented; no browser-facing consequential invocation |
| Provider capability profile | implemented | Tri-state feature evidence and deterministic fingerprints; no active network probes yet |
| Chat Completions tool-call normalization | implemented | Strict single-choice assistant normalization; validates IDs, JSON-object args and finish reason; tests authored, not executed |
| Tool-result association | implemented | Exact call-ID association; rejects missing, duplicate, foreign IDs and non-Boolean error flags; tests authored, not executed |
| Responses API / streaming event adapter | planned | No Responses API parser or streaming-delta assembler yet |
| Repository-aware coding workflow / sandbox | planned | Not implemented |
| Web UI / Docker Compose / VS Code extension | planned | Not implemented |
| Quality gate / clean-install smoke test | planned | No local execution environment in this session |

Do not infer deployment readiness from the presence of the package core.

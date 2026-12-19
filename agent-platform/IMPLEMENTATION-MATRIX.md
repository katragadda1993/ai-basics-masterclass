# Implementation matrix

Status meanings: **implemented** means source exists; **tested** means tests have actually run in a supported environment; **experimental** means partial behavior without release guarantees; **planned** means not implemented.

| Capability | Status | Evidence / limitation |
|---|---|---|
| Python package metadata | implemented | Direct dependencies pinned; no transitive lockfile yet |
| MCP stdio subprocess client | experimental | Official SDK adapter; allowlisted command, bounded argv, timeout and workspace cwd containment; runtime tests not run |
| MCP Streamable HTTP client | experimental | Legacy SDK v1 and separate 2026-07-28 stateless HTTP adapters; DNS resolution/pinning and full protocol acceptance remain outstanding |
| MCP server lifecycle registry | experimental | Injectable connection factory; no durable config or reconnect supervisor |
| MCP catalog cache and schema validation | implemented | Deterministic digest, deep-copy isolation and pre-dispatch schema validation |
| MCP exact grants and approval gate | experimental | Operator/server/tool/risk grants; single-use argument/catalog-bound approvals and pre-write audit intent |
| GitHub-shaped local MCP fixture | implemented | Credential-free fixture only; official GitHub MCP server is not configured |
| MCP resources/prompts/OAuth/subscriptions | planned | Not implemented |
| Privacy-safe diagnostic traces | implemented | Bounded recursive redaction and stable failure categories; no prompt/file/tool payloads allowed |
| Deterministic mock provider/tool loop | implemented | Tool-call ID association, continuation and bounded loops |
| Chat Completions normalization | implemented | Strict assistant/tool-call contract |
| Generic Chat Completions stream assembler | implemented | Bounded decoded-chunk assembly; unit tests authored, runtime execution pending |
| Ollama non-streaming provider | implemented | Native /api/chat; loopback literal-IP only; MockTransport tests authored, runtime execution pending |
| Ollama NDJSON streaming adapter | implemented | Bounded line/chunk/total bytes, strict completion validation and normalized tool calls; MockTransport tests authored, runtime execution pending |
| Responses API and non-Ollama provider adapters | planned | Not implemented |
| Active model capability probes | experimental | Bounded orchestration exists; no concrete live provider probe |
| General coding benchmark v1 | implemented | Ten fixed tasks and objective criteria; runner/baseline not complete |
| Linux kernel/driver benchmark v1 | implemented | Ten tasks pinned to upstream commit; runner/baseline not complete |
| Repository-aware coding workflow / sandbox | planned | Not implemented |
| Web UI / Docker Compose / VS Code extension | planned | Not implemented |
| Full quality gate / clean-install smoke test | planned | Not run |

Do not infer deployment readiness from the presence of the package core.

## Provider streaming contract — 2026-12-20

The Ollama stream adapter consumes native NDJSON rather than treating it as SSE.
It rejects truncated streams and enforces chunk, per-line and total-byte budgets.
It assembles a normalized turn but does not yet expose incremental UI progress
or invoke tools. Those remain separate workflow and security-gate integration work.

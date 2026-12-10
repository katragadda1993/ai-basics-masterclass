# Product status

Last repository update: 2026-12-10

| Area | Status | Evidence / limitation |
|---|---|---|
| Standalone agent-platform folder | Implemented | Separate from curriculum |
| Web UI, Ollama chat, SQLite task history | Implemented | Local model must be installed |
| MCP policy, catalog, schema validation and invocation gate | Implemented | Transport-independent primitives |
| MCP one-time approval tickets | Implemented; runtime verification pending | Optional hash-only SQLite ledger |
| MCP stdio/Streamable HTTP adapter | Implemented; partial integration test added | Official SDK 2.x, allowlists, bounded pagination/deadlines |
| Local mock MCP server | Implemented; tests added, execution pending | Real stdio subprocess; tool/resource/prompt, invocation and client deadline fixture |
| GitHub MCP integration | Planned | No product-side server configured |
| Remote MCP acceptance suite | Planned | OAuth, reconnect, cancellation, failure injection pending |
| MCP settings UI and persistent registry | Planned | Not wired into web UI |
| Durable task worker and event stream | Planned | Current task API is synchronous |
| Repository-aware coding workflow | Planned | No repository mutation or command execution |
| VS Code extension | Planned | Not implemented |
| Docker sandbox/native execution profiles | Planned | No sandbox claim |
| Research/data/browser/business workflows | Planned | Not implemented |
| Evaluation benchmark | Planned | Not implemented |

## Quality-gate record

- GitHub writes and subsequent file retrieval: verified in this run.
- MCP stdio discovery/invocation and timeout tests: added, not executed.
- Full/focused tests, lint, type checks, dependency audit, clean install and smoke test: not run in this environment.
- Benchmark impact: unmeasured.
- Remaining risks: DNS rebinding, OAuth/credential vault, server registry/UI, explicit cancellation/progress, remote acceptance tests and runtime verification.
- No release or production-readiness claim. Hosted CI remains unchanged.

## Design review (this session)

Added an SDK-native mock server and a real stdio integration test. Compared in-process SDK testing (fast but skips subprocess framing), a hand-built fake JSON-RPC process (duplicates protocol logic), and an SDK-native stdio fixture (chosen because it exercises actual framing and lifecycle without external credentials).

The tests cover successful process startup, discovery of tool/resource/prompt, invocation and a deliberately slow tool that must hit the client deadline. Disconnect/reconnect and protocol-level cancellation remain untested. The fixture is isolated under tests/fixtures and does not grant filesystem or shell capabilities to the agent.

Quality gate was not run because no local repository checkout/runtime is available. No test, lint, type, security or smoke result is claimed. No benchmark improvement is claimed.

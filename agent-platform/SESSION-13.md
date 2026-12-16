# Session 13 — MCP policy hardening follow-up

Date: 2026-12-16

## Additional changes

- Corrected the trust boundary: tool annotations are not authorization evidence. Operator-owned risk overrides are now part of the cached catalog digest; unknown tools default to `write`.
- Normalized MCP SDK `input_schema`/`inputSchema` names before JSON Schema validation.
- Added strict workspace working-directory containment for stdio child processes and cleanup if startup/initialization fails.
- Added negative tests for command allowlisting, workspace escape, mutable argv and argument cardinality.
- Fixed the NUL-byte guard to test an actual NUL character rather than the literal characters `\\x00`.

## Commits

- `39109ab75067af7dab81fc9bea07933759f36084` operator-owned risk labels
- `645df81137d8327b203b5d629e67a12e908ff814` host requires explicit operator classification
- `e541ba198dc2b306e807d5d63f353ee1fca9715e` integration test explicitly classifies fixture reads
- `6c4b6b57ab8b4917606b74f3885ec2935cec2381` policy regression tests
- `f03e2b9f6a2c56cef6a77dbe01340a05359bc2d7` SDK schema alias normalization
- `cfd163b67a550a5619132d43fcbb936e615af59a` workspace containment and startup cleanup
- `78ea5df78c8e7124bafe33577b3f660d29d4265d` stdio configuration negative tests
- `cb5549367eba048d25dd49268b4dad8c7d68ba76` actual NUL-byte validation
- `3f4cade8000704c2efb6397c4ac6fe37874a6b17` product README
- `9332e49d8345901515319771ef31ac4da512fec0` session 12 report

## Current MCP specification note

The current official MCP specification is `2026-07-28`. Its Streamable HTTP transport is stateless, uses per-request POST, requires `MCP-Protocol-Version` and `Mcp-Method` (plus `Mcp-Name` for named operations), and uses response-scoped SSE where applicable. This implementation currently supports only the legacy SDK stdio API surface; it does not claim 2026 Streamable HTTP conformance. References: https://github.com/modelcontextprotocol/modelcontextprotocol/tree/main/docs/specification/2026-07-28 and https://github.com/modelcontextprotocol/python-sdk.

## Verification

All changed paths and commit IDs were read back from GitHub. The repository connector cannot execute Python. Pytest, Ruff, mypy, dependency resolution, security scan and clean-install/smoke tests were not run. No test pass is claimed and no lockfile was generated.

## Remaining security/reliability gaps

Server lifecycle registry, remote transport/OAuth, secrets vault, tool list pagination, resources/prompts, cancellation/progress, reconnect handling, audit event persistence, authenticated approval operator identity/CSRF, and full local-only egress enforcement remain absent. The approval ticket is consumed before external dispatch: this prevents replay but a crash after consumption and before/after remote execution can leave an uncertain outcome. No automatic retry should be added until idempotency keys or reconciliation exist.

## Next milestone

Add a registry and lifecycle manager with secret references and a second independent local MCP test server; implement Streamable HTTP against the current specification and negative tests for malformed responses, timeout, cancellation, disconnect/reconnect and catalog refresh. Keep web-facing writes disabled until operator authentication and CSRF protections exist.
# Session 82 — MCP stdio crash recovery handoff

Date: 2027-01-01

## Repository inspection

Inspected the current `agent-platform/` tree, `SESSION-81.md`, production dependency pin, and the isolated MCP SDK v2 experiment. The experiment already contains two additional failure-path tests beyond the Session 81 handoff: abrupt child-process exit and fresh-client recovery, plus recovery after cancellation. Production still pins MCP SDK v1.30.1; no production migration was made.

## Current public SDK check

Checked the official MCP Python SDK release page on 2027-01-01. The latest stable v2 release remains v2.4.1, published 2026-12-21. The official documentation says v2 supports protocol revision `2026-07-28`, stdio, Streamable HTTP and SSE, and requires Python 3.11+:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/get-started/installation/
- https://py.sdk.modelcontextprotocol.io/whats-new/

## Shipped artifact

Updated `experiments/mcp-sdk-v2/README.md` to accurately document the current real-subprocess test coverage:
- Abrupt child exit without an MCP response.
- Failure must not be treated as successful completion.
- Recovery through a fresh client and child process.
- Recovery after cancellation without replaying the interrupted request.
- Explicit distinction between a fresh-client restart test and a production reconnect manager.

Commit: `3455dae18bbce6bcab36b402b0d865af8ffb18cf`

The README update was accepted by GitHub. A subsequent read-back is required to verify the committed file contents.

## Design choice

Three approaches were considered:
1. Retry the failed tool call automatically — rejected because the server may have performed an external side effect before the connection failed.
2. Reconnect and replay the in-flight call — rejected for the same ambiguous-completion/idempotency risk.
3. Reconnect with a fresh client but do not replay the interrupted call — selected and documented. The task layer must surface an indeterminate result and require an idempotency key or explicit user decision before any retry.

## Verification

- Repository and prior handoff inspection: completed.
- Official SDK release/documentation lookup: completed.
- README commit: succeeded.
- GitHub post-commit read-back: pending.
- pytest, Ruff, mypy, dependency audit and clean-install: not run. This connector-only session has no local Python execution environment; no test pass count is claimed.

Run locally:

```bash
cd agent-platform/experiments/mcp-sdk-v2
uv sync --extra dev
uv run pytest -q test_probe.py test_inmemory_servers.py test_stdio_transport.py
```

## Risks and benchmark impact

- Abrupt-exit test accepts transport failure or an MCP error result; it rejects a successful result.
- Fresh-client recovery is not equivalent to reconnecting the same live client or a durable host reconnect policy.
- Cancellation propagation does not prove third-party external work has stopped.
- Production remains on SDK v1.30.1. No GitHub credentials or official GitHub MCP connection is configured by these fixtures.
- No general coding benchmark or Linux kernel benchmark was run; benchmark results are unchanged.
- No hosted CI was added.

## Next milestone

Verify the README read-back, then run the isolated v2 suite in Python 3.11+ with its lockfile. Next implement/verify the production host's approval gate around MCP invocation before considering SDK v2 migration. Preserve no-replay semantics for ambiguous transport failures.

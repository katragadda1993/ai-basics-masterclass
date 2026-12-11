# MCP lifecycle manager

The registry is declarative and does not launch processes. The application
must explicitly construct `MCPManager` with an operator-maintained executable
allowlist, a workspace root, and an HTTP host allowlist. Call `start(name)`
only after the server configuration has been reviewed and enabled. The manager
resolves environment-variable references at connection time; status objects
contain counts and state only, never secret values or raw exception messages.

`start()` connects using the official SDK adapter and discovers tools,
resources and prompts. `stop()` closes the session. `close()` attempts to
close every tracked session and reports aggregate shutdown failure. Startup is bounded by `startup_timeout` (30 seconds by default; configure a
positive value when constructing the manager). A timeout records `TimeoutError`
and closes a partially opened session. Capability discovery uses an
`asyncio.TaskGroup`: if one discovery request fails, sibling requests are
cancelled before the session is closed. Status records only the exception class. Reconnect is an explicit stop/start (a new SDK client); no
automatic retry is performed.

This lifecycle layer does not grant tools. Every invocation must still pass
through `MCPHost` with a separately managed `ToolGrant` and approval ticket.
Tool descriptions and outputs remain untrusted. The current manager is an
in-process owner: process restart drops live sessions and the operator must
start enabled servers again. OAuth, remote credential headers, health
monitoring and durable lifecycle state are not implemented here.

Example construction:

```python
manager = MCPManager(
    registry,
    workspace_root=Path("/workspaces/project"),
    allowed_commands=frozenset({"/usr/bin/python3"}),
    allowed_http_hosts=frozenset({"mcp.example.org"}),
)
status = await manager.start("review-tools")
```

Do not populate `allowed_commands` or `allowed_http_hosts` from registry
input. They are operator policy, not model- or server-controlled settings.


## Invocation deadlines and cancellation

The MCP host applies a configurable per-tool invocation deadline (default: 60
seconds) around transport dispatch. A timeout cancels the in-flight coroutine
and propagates as `TimeoutError`; caller cancellation is propagated unchanged.
The host does not retry. In particular, if a remote write times out, the remote
server may already have committed it. Inspect remote state and obtain a fresh
approval before any retry. A client-side cancellation is not proof that a
remote server stopped processing.

Configure the host with `MCPHost(catalog, invocation_timeout=30.0)`. The value
must be positive. This deadline bounds the local await, not the remote server's
durability or rollback behavior.


## Shutdown failure and recovery

A connection is removed from the manager only after its transport shutdown
completes successfully. If shutdown raises, the manager records an error state
using the exception type only and retains the connection handle. An operator or
the application shutdown path can retry `stop()`/ `close()`; the manager must
not report `stopped` while cleanup is unresolved. This is best-effort process
cleanup, not proof that a remote peer has terminated work already accepted.

Do not automatically restart or replay a tool call after a shutdown failure.
Inspect the audit trail and remote state first because a write may have taken
effect before the transport failed.

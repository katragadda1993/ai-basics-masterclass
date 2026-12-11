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

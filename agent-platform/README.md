

## Shared MCP invocation boundary

```python
gate = MCPInvocationGate(
    catalog=catalog,
    approvals=approval_store,
    connection_for=connected_server,
    grant_check=operator_grants.allows,
)
```

Call `prepare(operator, server, tool, arguments)` to validate the discovered
schema and create an argument-bound approval ticket for write/consequential
tools. A reviewed operator approval must be recorded in the approval store.
Then call `invoke(..., approval_ticket=ticket)`. Read tools still require an
exact operator grant but do not require a ticket. The gate validates again at
invocation time, checks grants outside the model, consumes write tickets
atomically before transport invocation, and resolves a connection only after
authorization. Never expose approval ticket IDs to the model.

The gate is a reusable primitive, not yet a browser/API endpoint. The product
still needs authenticated operator identity, CSRF protection, durable grant
management and an approval inbox before exposing consequential calls to a UI.

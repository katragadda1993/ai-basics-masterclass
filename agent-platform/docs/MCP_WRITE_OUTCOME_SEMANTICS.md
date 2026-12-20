# MCP write timeout and cancellation semantics

A timeout or cancellation after a write call has been handed to a transport does
**not** prove that the remote operation failed. The server may have completed the
side effect while its response was delayed or lost. The invocation audit therefore
records `side_effect_status: "unknown"` for write/consequential calls that time
out, are cancelled, or raise after dispatch. A successful response records
`"completed"`; read-only calls use `"not_applicable"`.

Approval tickets are consumed before transport invocation and are single-use.
The host must not automatically retry a write after an ambiguous outcome. The
operator should inspect the remote system before authorizing a new attempt.
Where a server supports an application-level idempotency key, a future adapter
may add one, but transport-level MCP request IDs alone are not a guarantee of
exactly-once side effects.

Run the focused regression test:

```bash
pytest -q tests/test_mcp_invocation.py
```

The test is authored; runtime verification is pending. Durable event persistence
remains the responsibility of the configured audit sink.

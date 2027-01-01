# MCP reconnect policy

The registry retries only explicitly classified transient transport errors. It
never retries a tool invocation; reconnect is a connection/catalog operation.

- Maximum attempts: 10.
- Maximum backoff delay: 30 seconds.
- Exponential backoff is capped by the configured maximum.
- Invalid retry parameters are rejected before disconnecting a healthy session.
- Cancellation propagates immediately.
- Protocol, schema and policy errors are not retried.

The 30-second cap bounds each sleep, not the entire reconnect operation. The
transport factory must still apply its own connection and discovery deadlines.
A future supervisor should add an overall reconnect deadline before enabling
automatic background recovery.

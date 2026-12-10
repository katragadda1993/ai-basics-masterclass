# MCP transport adapter

## Supported implementation in this revision

The product now has an adapter over the official Model Context Protocol Python SDK
2.x. The SDK handles protocol-version discovery/legacy negotiation and the standard
stdio and Streamable HTTP transports. This implementation is an adapter primitive;
it is not yet connected to the web settings UI or durable server registry.

### Configure a local stdio server

Construct an MCPServerConfig in application code with:

- a stable server_id;
- transport="stdio";
- an absolute executable path;
- args as an immutable tuple;
- cwd and workspace_root;
- only explicitly approved environment variables.

Pass the exact executable in allowed_commands when creating MCPConnection.
The process environment is not inherited wholesale: the SDK uses its small
platform allowlist and merges only the explicit env mapping. Keep credentials out
of command-line arguments and source files. The current UI and OS-keychain-backed
secret resolver are not implemented.

### Configure Streamable HTTP

Use transport="streamable_http" and an endpoint. HTTPS hosts must be explicitly
listed in allowed_http_hosts. Plain HTTP is accepted only for loopback IP
addresses. URL-embedded credentials and fragments are rejected. OAuth, custom
authorization headers, dynamic DNS/IP pinning, and UI-managed host grants are not
implemented yet; do not work around this by placing tokens in URLs.

### Lifecycle and limits

Use the connection as an async context manager. Leaving the context closes the
SDK client and stdio child process. To reconnect, construct and enter a new
connection. Tool/resource/template/prompt listing follows next_cursor until
complete, with a page limit and repeated-cursor detection. Each list/call operation
has a deadline. A timeout cancels the local request coroutine, but a remote server
may already have completed a write; never retry an ambiguous write automatically.

The SDK call result is returned as structured JSON. Before model exposure, pass it
through MCPHost, which validates arguments, enforces local grants and approvals,
and applies result size limits. Tool descriptions and output remain untrusted.

## Protocol and SDK compatibility

- SDK: official modelcontextprotocol/python-sdk, 2.x API (minimum 2.0.0).
- Protocol: SDK auto mode, supporting the 2026-07-28 protocol and legacy
  2025-era negotiation where the server supports it.
- Transports: stdio and Streamable HTTP.
- Legacy SSE is deliberately not selected for new connections.
- OAuth support is deferred; remote servers should be treated as unauthenticated
  unless an independently secured reverse proxy is configured.

References:
- https://github.com/modelcontextprotocol/python-sdk
- https://py.sdk.modelcontextprotocol.io/client/transports/
- https://py.sdk.modelcontextprotocol.io/client/

## Security boundaries and remaining work

The command and HTTP host allowlists are supplied by the trusted application
configuration, never by model output. The stdio working directory must remain
inside the configured workspace root. The current endpoint guard is a
configuration-time check; production deployment still needs DNS resolution/IP
pinning or an egress proxy to prevent DNS rebinding. Secrets vault integration,
OAuth, server registry persistence, progress notifications, explicit protocol
cancellation propagation, lifecycle supervision, and guided settings UI remain
planned. No connected third-party account is assumed or configured by this code.

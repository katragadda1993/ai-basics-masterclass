# MCP transport adapter

## Credential-free local server

Install the product and development dependencies, then run:

    python -m pip install -e '.[dev]'
    pytest tests/test_mcp_stdio_integration.py -v

The fixture at tests/fixtures/mock_mcp_server.py exposes tools, a resource and a
prompt over stdio. Tests launch it as a subprocess through the product SDK adapter,
verify discovery and invocation, and exercise a deliberately slow tool against a
one-second client deadline (tests/test_mcp_stdio_timeout.py). No network or external account
is needed. This is not a substitute for the pending remote-server acceptance suite.

## Configure stdio

Use a stable server ID, transport="stdio", an absolute executable path, immutable
argument tuple, cwd, workspace_root and only explicitly approved environment
variables. Pass the exact executable in allowed_commands. The SDK uses a small
platform environment allowlist and merges only the explicit env mapping. Runtime-loader
and interpreter override variables (including `LD_*`, `DYLD_*`, `PYTHONPATH`,
`PYTHONHOME`, `NODE_OPTIONS`, shell startup variables and related keys) are rejected
in the SDK adapter itself, even when callers bypass the declarative registry. Keep
credentials out of command-line arguments and source files. The adapter also caps
configuration at 64 variables, 16 KiB per value and 64 KiB aggregate UTF-8 key/value
bytes to prevent oversized child environments. UI and OS-keychain secret resolution
are not implemented.

## Configure Streamable HTTP

Use transport="streamable_http". HTTPS hosts must be explicitly listed in
allowed_http_hosts. Plain HTTP is accepted only for loopback IP addresses.
URL-embedded credentials and fragments are rejected. OAuth, custom authorization
headers, dynamic DNS/IP pinning and UI-managed host grants are not implemented.

## Lifecycle and limits

Use the connection as an async context manager. Leaving the context closes the
SDK client and stdio child process. Reconnect by creating a fresh connection.
Tool/resource/template/prompt listing follows next_cursor until complete, with
page limits and repeated-cursor detection. Each list/call operation has a deadline.
A paginated discovery operation shares one end-to-end deadline across every page,
so a slow server cannot multiply the configured timeout by the page limit.
A timeout cancels the local request coroutine, but a remote server may already
have completed a write; never retry an ambiguous write automatically.

Before model exposure, route results through MCPHost for grants, approval and
size limits. Tool descriptions and outputs remain untrusted.

## Compatibility

- Official modelcontextprotocol/python-sdk, 2.x API; dependency floor is 2.4.1.
- SDK auto mode probes modern servers and falls back to legacy initialization.
- Transports: stdio and Streamable HTTP; legacy SSE is not selected for new use.
- SDK 2.4.1 (released 2026-12-21) includes bounded JSON decoding for Streamable
  HTTP request bodies and bounded logging changes. This is a dependency floor,
  not evidence that the product's full acceptance suite has passed.

References:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://github.com/modelcontextprotocol/python-sdk
- https://py.sdk.modelcontextprotocol.io/client/transports/
- https://py.sdk.modelcontextprotocol.io/client/

## Security gaps

Command and HTTP host allowlists come from trusted application configuration,
never model output. The stdio working directory must remain inside the workspace.
The endpoint guard is configuration-time only; production still needs DNS/IP
pinning or an egress proxy to prevent DNS rebinding. OAuth, secrets vault,
persistent server registry, progress notifications, explicit protocol cancellation,
lifecycle supervision and guided settings UI remain planned. No third-party account
is assumed configured.

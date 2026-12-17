# Streamable HTTP MCP adapter

This adapter uses the official MCP Python SDK v1 transport API and is deliberately
separate from the stdio adapter. The project pin is raised to the maintained v1
release that includes same-origin redirect handling; do not downgrade it without
a redirect credential-leak regression test.

## Endpoint policy

- HTTPS is required for non-loopback hosts.
- Cleartext HTTP is permitted only for literal loopback IPs (for local test servers).
- The hostname must exactly match an operator-supplied allowlist.
- User-info, query strings and fragments are rejected. Put credentials in headers
  supplied by the application secret resolver; never put them in URLs.
- Header values are excluded from configuration reprs. Callers must also redact
  request exceptions and never serialize the config or headers to model context.
- The SDK's same-origin redirect behavior is a security dependency. Network egress
  filtering and DNS-rebinding defenses remain deployment responsibilities.

## Usage

Construct `MCPHTTPServerConfig` from trusted operator settings, resolve secret
references into `headers` immediately before constructing `MCPHTTPConnection`,
then pass a factory for that connection to `MCPServerRegistry`. The registry and
secure dispatch remain responsible for grants and approval; successful discovery
does not grant permission to invoke tools.

The adapter implements tool listing and invocation only. Resource/prompt listing,
OAuth authorization-code flows, reconnect supervision, progress subscriptions,
pagination cursors and the stateless 2026-07-28 protocol are not claimed. SDK v1
speaks the legacy initialize/session protocol revision; migrate the whole SDK
surface to v2 before claiming 2026-07-28 support.

## Compatibility

The v1 SDK is intentionally retained because the current stdio adapter imports
v1 APIs. SDK v2 is a breaking migration (renamed Streamable HTTP helper, changed
stream tuple, new httpx2 transport and broad server API changes). Do not mix v1
and v2 imports in one installation.

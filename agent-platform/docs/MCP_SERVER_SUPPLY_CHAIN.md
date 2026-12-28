# MCP server supply-chain baseline

**Reviewed:** 2026-12-28 (upstream release re-check)  
**Scope:** Optional third-party MCP server processes used by this product. These are deployment recommendations, not bundled dependencies or proof that any server is installed.

## Current upstream release review

The official `modelcontextprotocol/servers` release page lists **v2.10.0 (2026-12-25)** as the latest release at review time (signed release commit `aeb33c4`). It publishes filesystem `2.6.0`, fetch `2026.12.25`, and git `2026.12.25`. v2.10.0 fixes a further `mcp-server-git` credential leak in error messages (GHSA-wmqp-mjqx-wrvr): errors could include credentials embedded in remote URLs. The release also includes filesystem symlink-move and bounded-read fixes.

| Server package | Minimum version recommended here | Reason |
|---|---:|---|
| `@modelcontextprotocol/server-filesystem` | `2.6.0` | Current v2.10.0 package; includes fixes for symlink-source moves and bounded whole-file reads. |
| `mcp-server-fetch` | `2026.12.25` | Current package published in signed upstream release v2.10.0. |
| `mcp-server-git` | `2026.12.25` | v2.10.0 fixes credential disclosure in Git error messages (GHSA-wmqp-mjqx-wrvr), in addition to the v2.9.0 remote-command/URL redaction fix. |

These are minimum security floors based on the cited release notes, not a claim that the packages have no other vulnerabilities. Prefer the latest reviewed, signed release and re-check advisories before every deployment.

## Installation examples

Pin versions explicitly; do not use floating `latest` tags in reproducible environments.

```bash
# Filesystem server (scope it to one dedicated workspace only)
npx --yes @modelcontextprotocol/server-filesystem@2.6.0 /absolute/path/to/approved-workspace

# Git server (run from a dedicated checkout; do not pass untrusted remote ext:: URLs)
uvx mcp-server-git@2026.12.25 --repository /absolute/path/to/approved-workspace

# Fetch server (network access still needs an egress policy)
uvx mcp-server-fetch@2026.12.25
```

Before enabling any server, verify the package provenance, package manager lockfile, executable path, process environment and exact workspace/network scope. Stdio servers inherit the host process user's privileges and environment. Do not pass broad environment dumps or cloud credentials to a child process.

## Host-side controls that remain mandatory

- Treat server descriptions, annotations, resources and tool results as untrusted input.
- Assign read/write/consequential risk from operator-reviewed policy, never from server-provided annotations.
- Default unknown tools to write; require an exact operator grant and argument-bound approval for writes.
- Keep filesystem roots narrow. Reject path traversal and symlink escapes in the host as well as in the server.
- Restrict outbound network access for fetch/browser servers. A tool-level URL allowlist alone is not an SSRF boundary.
- Do not expose remote MCP endpoints to untrusted configuration until DNS resolution is pinned through connection establishment or an enforced egress proxy/firewall blocks loopback, private, link-local and metadata destinations, including redirect targets.
- Redact credentials from process arguments, logs, diagnostics and tool output. The Git server advisory demonstrates that even a remote URL string can contain shell commands or credentials.
- Keep server versions and hashes in the operator's deployment inventory; re-run the security acceptance suite after upgrades.

## Explicit non-claims

This repository does not bundle or launch the official GitHub MCP server. A local GitHub-shaped fixture is not GitHub access. No GitHub credentials are configured by these examples. OAuth and remote server lifecycle remain separate integration work.

## Verification status

This is a supply-chain review and operator baseline. No package installation, signature verification, server launch or integration test was run as part of this review. Do not mark the listed servers as installed or tested based on this document.

## Sources

- [Official MCP servers releases](https://github.com/modelcontextprotocol/servers/releases) — signed v2.10.0 commit `aeb33c4`, 2026-12-25; includes GHSA-wmqp-mjqx-wrvr remediation for mcp-server-git. v2.9.0, 2026-12-18.
- [MCP Streamable HTTP 2026-07-28](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx) — Origin validation, localhost binding, authentication and transport requirements.
- [MCP security best practices](https://modelcontextprotocol.org/docs/2026-07-28/tutorials/security/security_best_practices) — DNS rebinding, redirect-target validation and egress controls.


## Remote DNS rebinding boundary — host implementation

The stateless 2026-07-28 HTTP adapter now refuses DNS-name endpoints unless an
operator supplies `egress_proxy`. The adapter routes requests through that
proxy, disables redirects, and disables ambient proxy/environment discovery
(`trust_env=False`) so deployment environment variables cannot silently
change the egress path. The proxy is a trusted security component: it
must resolve each destination at connection time, reject loopback/private/
link-local/metadata/special-use destinations unless explicitly authorized,
and repeat validation for every CONNECT and redirect. A proxy that merely
forwards traffic without destination enforcement does not satisfy this
contract.

Example configuration (the proxy must already be installed and hardened):

```python
StatelessHTTPConfig(
    server_id="remote-docs",
    endpoint="https://mcp.example.org/mcp",
    allowed_hosts=frozenset({"mcp.example.org"}),
    egress_proxy="http://127.0.0.1:3128",
)
```

The adapter rejects proxy URLs containing credentials, query strings or
fragments; cleartext proxy URLs must use a literal loopback address. Proxy
credentials should be supplied through the deployment's secret resolver, not
embedded in the URL. This is a fail-closed integration boundary, not a claim
that the product ships or configures a hardened proxy. The SDK-v1 adapter is
not covered by this new proxy setting and remains subject to its existing
deployment egress restrictions.

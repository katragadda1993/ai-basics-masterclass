# MCP server registry

The registry stores **configuration, not credentials**. Environment entries map a child-process variable name to a reference name in the platform environment (for example, `API_TOKEN -> AGENT_GITHUB_TOKEN`). Secret values must be injected by the operator at process launch or through a future OS-keychain integration; they are never stored in this JSON file.

## Current scope

- Stdio configurations contain one executable plus an argument array. Shell command strings are deliberately unsupported.
- Streamable HTTP configurations require HTTPS for remote hosts. Plain HTTP is accepted only for loopback development.
- Each server starts disabled and has an explicit allow-list of tool names.
- Registry writes use a same-directory temporary file, fsync, atomic replace and mode 0600 on POSIX.
- The registry does not start processes, discover tools, grant permissions or approve writes. The existing MCP host/policy layer remains the enforcement point.

## Security boundaries and limitations

Treat server executables, arguments, endpoint responses, tool descriptions and tool results as untrusted. Review executable paths and pin package versions. HTTP endpoint validation here is syntactic, not a complete SSRF defense: the future connection manager must resolve and re-check destination addresses, block metadata/private ranges as policy requires, and defend against DNS rebinding. Do not expose a remote MCP endpoint publicly without authentication and TLS.

## Alternatives considered

1. Database-backed registry: useful for multi-user deployments but adds migrations and transaction complexity before the UI exists.
2. Environment-only configuration: easy to deploy but poor for guided editing and per-server state.
3. Atomic local JSON configuration: selected for the single-user local-first milestone; it is portable and inspectable, while secret values remain outside the file.

Run focused tests with `pytest tests/test_mcp_registry.py -q`.

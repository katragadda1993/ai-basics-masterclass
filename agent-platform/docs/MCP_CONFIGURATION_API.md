# MCP configuration API

The management API stores declarations only. Saving a server never launches it, connects to it, discovers tools, or grants permissions.

## Scope and security
- Routes: `GET /v1/mcp/servers`, `PUT /v1/mcp/servers/{name}`, `DELETE /v1/mcp/servers/{name}`.
- Direct loopback clients only. The direct peer address is checked; forwarded headers are not trusted.
- Browser-originated requests must carry a plain HTTP Origin with a loopback IP literal and an authority (including port) exactly matching Host. Origin credentials, paths, queries and fragments are rejected. Requests without Origin remain supported for local CLI clients.
- Do not expose these routes through a public reverse proxy. Do not configure a proxy to rewrite the direct peer to loopback; this check is not authentication.
- Registry writes use the local registry's advisory lock and atomic replacement.
- Credentials are represented by environment-variable references. Secret values are not accepted in the registry schema.
- `enabled` is declarative state only; it is not a permission grant.
- Tool permissions remain separately managed by the policy layer.
- The current API does not provide remote OAuth, connection testing, or lifecycle management. Do not interpret a successful PUT as a successful server connection.

## Example
```bash
curl -s http://127.0.0.1:8000/v1/mcp/servers
curl -X PUT http://127.0.0.1:8000/v1/mcp/servers/local-tools \
  -H 'content-type: application/json' \
  -d '{
    "name": "local-tools",
    "transport": "stdio",
    "enabled": false,
    "command": "/usr/bin/python3",
    "args": ["-m", "your_mcp_server"],
    "env_refs": {"API_TOKEN": "LOCAL_TOOLS_API_TOKEN"},
    "allowed_tools": []
  }'
curl -X DELETE http://127.0.0.1:8000/v1/mcp/servers/local-tools
```

Use absolute executable paths. The SDK adapter separately enforces an executable allowlist and workspace-root scoping before stdio launch. A registry entry does not bypass those checks.

## Next lifecycle milestone
Implement an explicit test/connect operation that resolves environment references from the server process environment only, validates executable/endpoint against operator allowlists, negotiates MCP capabilities, fetches catalogs with bounded pagination/deadlines, caches validated schemas, records redacted audit events, and disconnects cleanly on timeout or cancellation.

# Authenticated approval tickets

The existing MCP approval store remains available for compatibility. New
consequential dispatch paths should use
`AuthenticatedApprovalStore` from
`agent_platform.mcp.authenticated_approval`.

The new store binds a random one-time ticket to the authenticated operator,
server ID, tool name, canonical complete argument digest, and expiry. Only the
SHA-256 token hash is persisted. Consumption is serialized with SQLite
`BEGIN IMMEDIATE` and fails closed for mismatches, expiry, and replay.

## Required integration sequence

1. Authenticate the human using the application identity/session layer.
2. Present the exact normalized tool action and full arguments for approval.
3. Issue a ticket using the authenticated principal; never accept operator IDs
   from model-generated tool arguments.
4. Re-authenticate at dispatch and consume the ticket immediately before the
   tool call.
5. Audit the principal, action digest, decision and outcome without logging
   ticket values or secret-bearing arguments.

This module is a durable authorization primitive, not a login system or UI.
The authenticated caller identity must be trustworthy. Per-tool grants,
workspace scoping, MCP server trust policy, CSRF protection and audit retention
remain separate enforcement requirements.

# Unified tool dispatch gate

```python
from agent_platform.mcp.secure_dispatch import secure_dispatch, ToolRisk
```

Use this gate for both MCP and native adapters. Resolve the operator identity
from the authenticated server-side session, never request JSON or model output.
The grant checker must consult server-side per-tool permissions. Read-only calls
require a grant; writes and consequential actions additionally require an
operator-bound, exact-argument, one-time approval ticket from
`AuthenticatedApprovalStore`.

The gate consumes the ticket immediately before invoking the adapter. It does
not itself provide login, CSRF protection, OAuth, sandboxing, or a durable
audit database. The audit callback receives identifiers and outcome only; it
must not enrich events with raw arguments or credentials. Adapter invocation
must independently enforce workspace scope and transport allowlists.

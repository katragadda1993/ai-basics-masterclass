# Server-side browser sessions

This module supplies an opaque session store and FastAPI dependency for the approval
API. It does **not** implement password login, identity federation, MFA or account
provisioning. The host must call `SQLiteSessionStore.create(operator_id)` only after
its own authentication flow succeeds. Never expose a session-creation endpoint that
accepts an operator ID from an unauthenticated browser request.

## Integration

```python
from fastapi import FastAPI
from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.web.approvals import create_approval_router
from agent_platform.web.sessions import SQLiteSessionStore, approval_session_dependency

sessions = SQLiteSessionStore("./data/sessions.sqlite")
approvals = SQLiteApprovalStore("./data/approvals.sqlite")
app = FastAPI()
app.include_router(create_approval_router(
    approvals,
    session_dependency=approval_session_dependency(sessions),
    csrf_secret=bytes.fromhex(os.environ["APPROVAL_CSRF_SECRET_HEX"]),
))
```

After a trusted login handler authenticates an operator, issue a token server-side,
then call `set_session_cookie(response, token)`. On logout, revoke the token from
the store and clear the cookie. The cookie is HttpOnly, Secure by default,
SameSite=Strict and path-scoped to /. Use HTTPS. Configure a 32-byte random CSRF
secret separately from all provider/MCP credentials.

Only SHA-256 token digests are stored. Expired sessions are rejected on lookup;
`revoke_expired()` supports bounded cleanup. Session IDs projected to the approval
router are the token digests, so CSRF HMACs are bound to the actual opaque session.
The store uses SQLite WAL and is intended for a single-host deployment. Multi-host
deployments require shared transactional session storage.

## Security limits

- Session issuance is a trusted application operation, not a public API.
- Add login rate limiting, MFA/SSO, account disablement checks, idle timeout policy,
  key rotation and security-event monitoring in the host identity layer.
- SameSite=Strict is defense-in-depth, not a replacement for the approval API's
  session-bound CSRF token.
- Secure cookies require HTTPS; tests use an HTTPS TestClient origin.
- This slice has not been runtime-tested in the GitHub connector environment.

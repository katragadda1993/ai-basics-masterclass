# Authenticated approval API

The optional FastAPI router exposes the existing SQLite approval inbox at
`/api/v1/approvals`. It does not create sessions or authenticate users.

## Required integration contract

The embedding app must provide `session_dependency` that validates a server-side
session or signed, HttpOnly, Secure, SameSite cookie and returns
`ApprovalSession(session_id, operator_id)`. It MUST NOT derive either value
from request JSON, query parameters, or caller-controlled headers. The session
identifier must be unguessable and rotated on login/privilege change.

Set `csrf_secret` to at least 32 cryptographically random bytes loaded from a
secret manager or OS key store. Do not reuse model/provider credentials. The
router returns a session-bound CSRF token from the authenticated
`GET /api/v1/approvals/csrf`; send it as `X-CSRF-Token` on approve/reject POSTs.
Tokens from another session are rejected. HTTPS and secure cookie attributes
remain the embedding application's responsibility.

## Endpoints

- `GET /api/v1/approvals`: operator-scoped pending tickets, expiry-ordered
  keyset pagination. The response omits tool arguments and argument hashes.
- `GET /api/v1/approvals/events`: operator-scoped decision audit history.
- `GET /api/v1/approvals/csrf`: session-bound CSRF token.
- `POST /api/v1/approvals/approve`: body `{"ticket":"..."}`.
- `POST /api/v1/approvals/reject`: body `{"ticket":"..."}`.

The ticket is visible only to the authenticated operator's browser. Never put
it in model context, logs, URLs, analytics or referrer-bearing links. Decisions
are persisted by SQLiteApprovalStore with their audit event in one transaction.
Unknown, expired, already-decided and other-operator tickets return the same 404.

## Example integration

```python
import os
from fastapi import FastAPI
from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.web.approvals import ApprovalSession, create_approval_router

app = FastAPI()
store = SQLiteApprovalStore("./data/approvals.sqlite")

def verified_session() -> ApprovalSession:
    # Replace this with your real session middleware. Never trust request fields.
    raise NotImplementedError("connect the application's verified session layer")

app.include_router(create_approval_router(
    store,
    session_dependency=verified_session,
    csrf_secret=bytes.fromhex(os.environ["APPROVAL_CSRF_SECRET_HEX"]),
))
```

The example intentionally cannot authenticate until the host application supplies
a verified session implementation. Do not deploy it with a placeholder dependency.

## Limitations

This router is an API slice, not a complete login/session implementation or web UI.
It does not supply rate limiting, cookie policy, TLS termination, session revocation,
or a production application factory. Add those at the host boundary before exposure.

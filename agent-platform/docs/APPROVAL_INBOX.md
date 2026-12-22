# Browser approval inbox

The dependency-free browser inbox is an authenticated UI shell around the existing
approval API. It does not create sessions or authenticate operators.

## Mount it

```python
from fastapi import FastAPI
from agent_platform.web import (
    SQLiteSessionStore, approval_session_dependency,
    create_approval_inbox_router, create_approval_router,
)

app = FastAPI()
sessions = SQLiteSessionStore("./data/sessions.sqlite")
session = approval_session_dependency(sessions)
app.include_router(create_approval_router(
    approval_store, session_dependency=session, csrf_secret=csrf_secret,
))
app.include_router(create_approval_inbox_router(session_dependency=session))
```

The host must provision `approval_store` and a random CSRF secret of at least
32 bytes from its secret manager. A trusted login flow must create the session
and call `set_session_cookie`; there is intentionally no public login or
session-issuance endpoint.

Open `/approvals`. The page fetches a session-bound CSRF token, lists only the
current operator's pending approvals, and submits approve/reject decisions to
the existing API. Dynamic values are inserted with DOM `textContent`, not
HTML parsing. Responses are marked `Cache-Control: no-store` and carry a
restrictive Content Security Policy.

## Security and limitations

- The inbox never invokes MCP tools directly. The invocation gate remains the
  only dispatch boundary.
- Approve/reject requests include `X-CSRF-Token`; server-side session identity
  is authoritative and never comes from browser JSON.
- Do not expose `SQLiteSessionStore.create()` to unauthenticated routes.
- This is a minimal operator inbox, not a login system, SSO/MFA implementation,
  multi-tenant admin console, or complete production frontend.
- The UI displays only metadata returned by the approval store; it does not
  expose raw tool arguments or secrets.
- Runtime browser/API tests must be run locally before deployment.

Focused test command: `pytest -q tests/test_approval_inbox.py tests/test_approval_web_api.py tests/test_web_sessions.py`.

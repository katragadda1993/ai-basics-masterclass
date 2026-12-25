# Application factory

The approval inbox and JSON API can now be mounted as one FastAPI application:

```python
import secrets
from agent_platform.web.app import create_app

app = create_app(
    "./data/agent-platform.sqlite3",
    csrf_secret=secrets.token_bytes(32),  # persist this deployment secret securely
)
```

Run locally from `agent-platform/` after installing the package and dependencies:

```bash
uvicorn agent_platform.web.app:app --factory
```

For this exact command, expose an application factory callable named `app` via a small host module that calls `create_app` with a stable secret and database path. The core factory intentionally does not invent a login flow or expose session issuance over HTTP.

## Authentication contract

The embedding application must authenticate the operator (prefer its existing OIDC/SSO/MFA layer) and then call `issue_operator_session(app, response, operator_id)`. Never call it based on an unverified request field, query parameter, or header. The helper sets an HttpOnly, SameSite=Strict cookie; production deployments must use HTTPS (`cookie_secure=True`, the default).

The API provides session-bound CSRF tokens at `GET /api/v1/approvals/csrf`. Approve/reject requests require `X-CSRF-Token`. The browser inbox is `/approvals`. Health is `/healthz`.

This is a composable local approval surface, not a complete identity provider or a production login system. Rate limiting, SSO/MFA, deployment secret rotation and end-to-end invocation-gate wiring remain separate release gates.

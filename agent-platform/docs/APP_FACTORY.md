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

Create a host module (for example `host.py`) after generating and securely storing a stable secret:

```python
import os
from agent_platform.web.app import create_app

app = create_app(
    os.environ.get("AGENT_DB", "./data/agent-platform.sqlite3"),
    csrf_secret=bytes.fromhex(os.environ["APPROVAL_CSRF_SECRET_HEX"]),
)
```

Then run `uvicorn host:app`. Do not rotate the CSRF secret on every process start; store it in an OS secret store or deployment secret manager. The core factory intentionally does not invent a login flow or expose session issuance over HTTP.

## Authentication contract

The embedding application must authenticate the operator (prefer its existing OIDC/SSO/MFA layer) and then call `issue_operator_session(app, response, operator_id)`. Never call it based on an unverified request field, query parameter, or header. The helper sets an HttpOnly, SameSite=Strict cookie; production deployments must use HTTPS (`cookie_secure=True`, the default).

The API provides session-bound CSRF tokens at `GET /api/v1/approvals/csrf`. Approve/reject requests require `X-CSRF-Token`. The browser inbox is `/approvals`. Health is `/healthz`.

This is a composable local approval surface, not a complete identity provider or a production login system. Rate limiting, SSO/MFA, deployment secret rotation and end-to-end invocation-gate wiring remain separate release gates.

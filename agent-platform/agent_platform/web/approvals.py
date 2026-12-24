"""Session-authenticated, CSRF-protected approval inbox routes.

The embedding application MUST provide a dependency that returns an ApprovalSession
only after validating its own server-side session or signed session cookie. Never
construct this object from request JSON or an unverified header.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
from dataclasses import dataclass
from typing import Annotated, Callable

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

from agent_platform.mcp.approval_store import SQLiteApprovalStore


@dataclass(frozen=True, slots=True)
class ApprovalSession:
    """Identity projected from trusted, already-authenticated session middleware."""

    session_id: str
    operator_id: str


class DecisionBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ticket: str


def _csrf_token(secret: bytes, session_id: str) -> str:
    return hmac.new(secret, b"approval-csrf-v1:" + session_id.encode("utf-8"),
                    hashlib.sha256).hexdigest()



def _encode_cursor(secret: bytes, operator_id: str, expires: float, ticket: str) -> str:
    payload = json.dumps(
        {"v": 1, "operator": operator_id, "expires": expires, "ticket": ticket},
        separators=(",", ":"), sort_keys=True,
    ).encode("utf-8")
    body = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature = hmac.new(secret, b"approval-cursor-v1:" + body, hashlib.sha256).digest()
    return body.decode("ascii") + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")


def _decode_cursor(secret: bytes, operator_id: str, cursor: str) -> tuple[float, str]:
    try:
        if not isinstance(cursor, str) or len(cursor) > 2048 or cursor.count(".") != 1:
            raise ValueError
        body, supplied = cursor.encode("ascii").split(b".", 1)

        def decode_component(value: bytes) -> bytes:
            decoded = base64.b64decode(
                value + b"=" * (-len(value) % 4), altchars=b"-_", validate=True,
            )
            if not value or not hmac.compare_digest(
                base64.urlsafe_b64encode(decoded).rstrip(b"="), value,
            ):
                raise ValueError
            return decoded

        signature = decode_component(supplied)
        if len(signature) != hashlib.sha256().digest_size:
            raise ValueError
        expected = hmac.new(secret, b"approval-cursor-v1:" + body, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError
        payload = json.loads(decode_component(body))
        if (
            not isinstance(payload, dict) or type(payload.get("v")) is not int or payload.get("v") != 1
            or payload.get("operator") != operator_id
            or isinstance(payload.get("expires"), bool)
            or not isinstance(payload.get("expires"), (int, float))
            or not math.isfinite(payload["expires"])
            or not isinstance(payload.get("ticket"), str) or not payload["ticket"]
            or set(payload) != {"v", "operator", "expires", "ticket"}
        ):
            raise ValueError
        return float(payload["expires"]), payload["ticket"]
    except (ValueError, UnicodeError, json.JSONDecodeError, TypeError):
        raise HTTPException(status_code=400, detail="invalid approval cursor") from None

def create_approval_router(
    store: SQLiteApprovalStore,
    *,
    session_dependency: Callable[..., ApprovalSession],
    csrf_secret: bytes,
) -> APIRouter:
    """Build an operator-scoped approval API; authentication stays app-owned.

    CSRF tokens are session-bound HMACs. The secret must be a random,
    deployment-managed value of at least 32 bytes and must never be a model
    credential. Decisions are persisted by SQLiteApprovalStore, which records
    the decision event in the same transaction.
    """
    if not isinstance(csrf_secret, bytes) or len(csrf_secret) < 32:
        raise ValueError("csrf_secret must contain at least 32 random bytes")

    router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])

    def current_session(
        session: ApprovalSession = Depends(session_dependency),
    ) -> ApprovalSession:
        if (
            not isinstance(session, ApprovalSession)
            or not isinstance(session.session_id, str) or not session.session_id.strip()
            or not isinstance(session.operator_id, str) or not session.operator_id.strip()
        ):
            raise HTTPException(status_code=401, detail="authentication required")
        return session

    def require_csrf(
        session: Annotated[ApprovalSession, Depends(current_session)],
        supplied: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
    ) -> ApprovalSession:
        expected = _csrf_token(csrf_secret, session.session_id)
        if not isinstance(supplied, str) or not hmac.compare_digest(expected, supplied):
            raise HTTPException(status_code=403, detail="CSRF validation failed")
        return session

    @router.get("/csrf")
    def get_csrf_token(
        session: Annotated[ApprovalSession, Depends(current_session)],
    ) -> dict[str, str]:
        return {"token": _csrf_token(csrf_secret, session.session_id)}

    @router.get("")
    def list_pending(
        session: Annotated[ApprovalSession, Depends(current_session)],
        limit: int = Query(default=50, ge=1, le=200),
        cursor: str | None = Query(default=None, max_length=2048),
    ) -> dict[str, object]:
        after_expires = after_ticket = None
        if cursor is not None:
            after_expires, after_ticket = _decode_cursor(
                csrf_secret, session.operator_id, cursor,
            )
        try:
            items = store.list_pending(
                session.operator_id, limit=limit,
                after_expires=after_expires, after_ticket=after_ticket,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        next_cursor = (
            _encode_cursor(
                csrf_secret, session.operator_id,
                float(items[-1]["expires"]), str(items[-1]["ticket"]),
            )
            if len(items) == limit else None
        )
        return {"items": items, "next": next_cursor}

    @router.get("/events")
    def list_events(
        session: Annotated[ApprovalSession, Depends(current_session)],
        limit: int = Query(default=50, ge=1, le=200),
        before_event_id: int | None = Query(default=None, ge=1),
    ) -> dict[str, object]:
        return {"items": store.list_events(
            session.operator_id, limit=limit, before_event_id=before_event_id,
        )}

    @router.post("/approve", status_code=status.HTTP_200_OK)
    def approve(
        body: DecisionBody,
        session: Annotated[ApprovalSession, Depends(require_csrf)],
    ) -> dict[str, str]:
        if not store.approve(body.ticket, session.operator_id):
            raise HTTPException(status_code=404, detail="pending approval not found")
        return {"status": "approved"}

    @router.post("/reject", status_code=status.HTTP_200_OK)
    def reject(
        body: DecisionBody,
        session: Annotated[ApprovalSession, Depends(require_csrf)],
    ) -> dict[str, str]:
        if not store.reject(body.ticket, session.operator_id):
            raise HTTPException(status_code=404, detail="pending approval not found")
        return {"status": "rejected"}

    return router

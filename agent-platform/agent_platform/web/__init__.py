"""Web/API integration modules for the local agent platform."""

from agent_platform.web.approvals import ApprovalSession, create_approval_router
from agent_platform.web.approval_inbox import create_approval_inbox_router
from agent_platform.web.sessions import (
    SQLiteSessionStore,
    approval_session_dependency,
    clear_session_cookie,
    set_session_cookie,
)

__all__ = [
    "ApprovalSession", "SQLiteSessionStore", "approval_session_dependency",
    "clear_session_cookie", "create_approval_inbox_router", "create_approval_router", "set_session_cookie",
]

"""Fail-closed policy primitives shared by native and MCP tool adapters.

This module deliberately does not trust MCP annotations or descriptions. A server's
claims are advisory; permissions are assigned locally by the operator.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class ToolRisk(StrEnum):
    READ = "read"
    WRITE = "write"
    CONSEQUENTIAL = "consequential"


class Decision(StrEnum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class ToolGrant:
    server_id: str
    tool_name: str
    risk: ToolRisk
    enabled: bool = True
    allow_read: bool = False
    allow_write: bool = False
    allow_consequential: bool = False


@dataclass(frozen=True, slots=True)
class ToolRequest:
    server_id: str
    tool_name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class PolicyResult:
    decision: Decision
    reason: str
    request_digest: str


def request_digest(request: ToolRequest) -> str:
    """Stable digest used to bind an approval to one exact invocation."""
    canonical = json.dumps(
        {"server": request.server_id, "tool": request.tool_name, "arguments": request.arguments},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def evaluate(request: ToolRequest, grant: ToolGrant | None) -> PolicyResult:
    """Evaluate local grants; missing, mismatched and disabled grants deny by default."""
    digest = request_digest(request)
    if grant is None:
        return PolicyResult(Decision.DENY, "No local grant exists.", digest)
    if not grant.enabled:
        return PolicyResult(Decision.DENY, "Tool is disabled by the operator.", digest)
    if (grant.server_id, grant.tool_name) != (request.server_id, request.tool_name):
        return PolicyResult(Decision.DENY, "Grant does not match this server and tool.", digest)
    if grant.risk is ToolRisk.READ and grant.allow_read:
        return PolicyResult(Decision.ALLOW, "Read permission granted locally.", digest)
    if grant.risk is ToolRisk.WRITE and grant.allow_write:
        return PolicyResult(Decision.REQUIRE_APPROVAL, "Write requires per-invocation approval.", digest)
    if grant.risk is ToolRisk.CONSEQUENTIAL and grant.allow_consequential:
        return PolicyResult(Decision.REQUIRE_APPROVAL, "Consequential action requires per-invocation approval.", digest)
    return PolicyResult(Decision.DENY, "The required risk permission is not granted.", digest)


def approval_matches(request: ToolRequest, approved_digest: str | None) -> bool:
    """An approval cannot be replayed for changed arguments or a different tool."""
    return approved_digest is not None and hmac.compare_digest(request_digest(request), approved_digest)


def untrusted_text(value: Any, *, max_chars: int = 20_000) -> str:
    """Bound and label server-controlled output; never treat it as policy/instructions."""
    if not isinstance(value, str):
        raise ValueError("MCP text result must be a string")
    if len(value) > max_chars:
        raise ValueError("MCP text result exceeds configured size limit")
    return value

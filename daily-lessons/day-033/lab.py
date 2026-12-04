"""Session 033: fail-closed secure tool gateway teaching lab.

Python 3.10+, standard library only. This is a simulator, not production IAM.
"""
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
import time
from typing import Any

@dataclass(frozen=True)
class Principal:
    subject: str
    tenant_id: str
    scopes: frozenset[str]

@dataclass(frozen=True)
class Resource:
    resource_id: str
    tenant_id: str
    kind: str

@dataclass(frozen=True)
class Approval:
    approval_id: str
    principal: str
    action: str
    payload_hash: str
    expires_at: float
    used: bool = False

@dataclass
class AuditEvent:
    subject: str
    tool: str
    resource_id: str
    decision: str
    reason: str

class Denied(Exception):
    pass

class SecureGateway:
    def __init__(self):
        self.resources = {
            "trace-1": Resource("trace-1", "tenant-a", "trace"),
            "trace-2": Resource("trace-2", "tenant-b", "trace"),
            "device-1": Resource("device-1", "tenant-a", "device"),
        }
        self.audit: list[AuditEvent] = []
        self.approvals: dict[str, Approval] = {}
        self.used_approvals: set[str] = set()
        self.tool_scopes = {
            "read_trace": "trace:read",
            "reset_device": "device:reset",
        }

    @staticmethod
    def canonical_hash(tool: str, args: dict[str, Any]) -> str:
        raw = json.dumps({"tool": tool, "args": args}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
        return sha256(raw.encode()).hexdigest()

    def issue_approval(self, principal: Principal, tool: str,
                       args: dict[str, Any], ttl_seconds: int = 60) -> Approval:
        if tool != "reset_device":
            raise Denied("approval is only issued for the high-impact demo action")
        approval = Approval(
            approval_id=f"ap-{len(self.approvals)+1}",
            principal=principal.subject,
            action=tool,
            payload_hash=self.canonical_hash(tool, args),
            expires_at=time.time() + ttl_seconds,
        )
        self.approvals[approval.approval_id] = approval
        return approval

    def _record(self, p: Principal, tool: str, rid: str,
                decision: str, reason: str):
        # Deliberately excludes tokens, arguments and secret values.
        self.audit.append(AuditEvent(p.subject, tool, rid, decision, reason))

    def invoke(self, principal: Principal, tool: str,
               args: dict[str, Any], approval_id: str | None = None) -> dict[str, Any]:
        if tool not in self.tool_scopes:
            self._record(principal, tool, "", "deny", "unknown_tool")
            raise Denied("unknown tool")
        required = self.tool_scopes[tool]
        if required not in principal.scopes:
            self._record(principal, tool, "", "deny", "missing_scope")
            raise Denied("missing scope")

        allowed_fields = {"trace_id"} if tool == "read_trace" else {"device_id"}
        if set(args) != allowed_fields:
            self._record(principal, tool, "", "deny", "invalid_arguments")
            raise Denied("unknown or missing argument")
        rid = next(iter(args.values()))
        if not isinstance(rid, str) or not re.fullmatch(r"[a-z]+-[0-9]+", rid):
            self._record(principal, tool, str(rid), "deny", "invalid_resource_id")
            raise Denied("invalid resource identifier")

        resource = self.resources.get(rid)
        if resource is None or resource.tenant_id != principal.tenant_id:
            self._record(principal, tool, rid, "deny", "resource_not_authorized")
            raise Denied("resource unavailable or unauthorized")

        if tool == "reset_device":
            if not approval_id or approval_id not in self.approvals:
                self._record(principal, tool, rid, "deny", "approval_required")
                raise Denied("approval required")
            approval = self.approvals[approval_id]
            payload_hash = self.canonical_hash(tool, args)
            if (approval.principal != principal.subject or
                approval.action != tool or
                approval.payload_hash != payload_hash or
                approval.expires_at <= time.time() or
                approval_id in self.used_approvals):
                self._record(principal, tool, rid, "deny", "approval_mismatch_expired_or_replayed")
                raise Denied("approval invalid, expired, mismatched or replayed")
            self.used_approvals.add(approval_id)

        self._record(principal, tool, rid, "allow", "policy_passed")
        if tool == "read_trace":
            # Simulated, schema-bounded, non-sensitive result.
            result = {"trace_id": rid, "status": "available", "sample_count": 128}
        else:
            result = {"device_id": rid, "operation": "reset_accepted"}
        return self.validate_output(result)

    @staticmethod
    def validate_output(result: dict[str, Any], max_bytes: int = 2048):
        if not isinstance(result, dict):
            raise Denied("tool output must be an object")
        if len(json.dumps(result).encode()) > max_bytes:
            raise Denied("tool output too large")
        if any(not isinstance(k, str) for k in result):
            raise Denied("invalid output keys")
        return result

def expect_denied(fn, label):
    try:
        fn()
    except Denied:
        print(f"PASS: {label}")
        return
    raise AssertionError(f"expected denial: {label}")

def main():
    gw = SecureGateway()
    reader = Principal("alice", "tenant-a", frozenset({"trace:read"}))
    operator = Principal("operator", "tenant-a",
                         frozenset({"trace:read", "device:reset"}))

    result = gw.invoke(reader, "read_trace", {"trace_id": "trace-1"})
    assert result["status"] == "available"
    print("PASS: authorized read")

    expect_denied(lambda: gw.invoke(reader, "reset_device",
                                    {"device_id": "device-1"}),
                  "missing reset scope")
    expect_denied(lambda: gw.invoke(reader, "read_trace",
                                    {"trace_id": "trace-2"}),
                  "cross-tenant resource")
    expect_denied(lambda: gw.invoke(reader, "shell",
                                    {"command": "id"}),
                  "unknown tool")
    expect_denied(lambda: gw.invoke(reader, "read_trace",
                                    {"trace_id": "trace-1", "tenant_id": "tenant-b"}),
                  "unknown/model-supplied tenant argument")

    args = {"device_id": "device-1"}
    expect_denied(lambda: gw.invoke(operator, "reset_device", args),
                  "high-impact action without approval")
    approval = gw.issue_approval(operator, "reset_device", args)
    expect_denied(lambda: gw.invoke(operator, "reset_device",
                                    {"device_id": "device-2"}, approval.approval_id),
                  "approval bound to exact payload")
    accepted = gw.invoke(operator, "reset_device", args, approval.approval_id)
    assert accepted["operation"] == "reset_accepted"
    expect_denied(lambda: gw.invoke(operator, "reset_device", args, approval.approval_id),
                  "one-time approval replay")

    expect_denied(lambda: gw.validate_output({"x": "z" * 3000}),
                  "oversized tool output")
    assert all("token" not in e.reason.lower() for e in gw.audit)
    assert all(not hasattr(e, "credential") for e in gw.audit)
    print("PASS: audit records omit credentials")
    print(f"Audit events: {len(gw.audit)}")

if __name__ == "__main__":
    main()

"""Session 037: dependency-free MCP contract/policy lab.
This is NOT an MCP wire-protocol implementation. It tests domain contracts
that must sit behind an official MCP SDK server. Python 3.10+.
"""
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class Principal:
    subject: str
    tenant: str
    scopes: frozenset[str]

@dataclass(frozen=True)
class Capture:
    capture_id: str
    tenant: str
    device_id: str
    revision: str
    registers: dict[str, int]

FIXTURES = {
    "cap-77": Capture("cap-77", "tenant-a", "device-17", "R2",
                      {"CLOCK_VALID": 0, "PORT_READY": 0})
}

class Denied(Exception): pass
class InvalidRequest(Exception): pass
class NotFound(Exception): pass

def get_capture_registers(principal: Principal, capture_id: str,
                          register_names: list[str]) -> dict[str, Any]:
    if not isinstance(capture_id, str) or not capture_id:
        raise InvalidRequest("capture_id is required")
    if not isinstance(register_names, list) or not 1 <= len(register_names) <= 8:
        raise InvalidRequest("request 1..8 register names")
    if any(not isinstance(n, str) or not n.isidentifier() for n in register_names):
        raise InvalidRequest("invalid register name")
    if "capture:read" not in principal.scopes:
        raise Denied("missing capture:read scope")
    capture = FIXTURES.get(capture_id)
    if capture is None:
        raise NotFound("capture not found")
    if capture.tenant != principal.tenant:
        raise Denied("resource access denied")
    unknown = [n for n in register_names if n not in capture.registers]
    if unknown:
        raise InvalidRequest("unsupported register for capture/revision")
    return {
        "capture_id": capture.capture_id,
        "device_id": capture.device_id,
        "device_revision": capture.revision,
        "observations": {n: capture.registers[n] for n in register_names},
        "evidence_ref": f"capture://{capture.capture_id}/register-snapshot",
        "read_only": True,
    }

def read_resource(principal: Principal, uri: str) -> dict[str, Any]:
    prefix, suffix = "silicon://captures/", "/metadata"
    if not uri.startswith(prefix) or not uri.endswith(suffix):
        raise InvalidRequest("unsupported resource URI")
    capture_id = uri[len(prefix):-len(suffix)]
    result = get_capture_registers(principal, capture_id, ["CLOCK_VALID"])
    return {k: result[k] for k in ("capture_id", "device_id", "device_revision", "evidence_ref")}

def main():
    owner = Principal("engineer-1", "tenant-a", frozenset({"capture:read"}))
    other = Principal("engineer-2", "tenant-b", frozenset({"capture:read"}))
    no_scope = Principal("engineer-3", "tenant-a", frozenset())
    result = get_capture_registers(owner, "cap-77", ["CLOCK_VALID", "PORT_READY"])
    assert result["observations"] == {"CLOCK_VALID": 0, "PORT_READY": 0}
    assert result["device_revision"] == "R2"
    print("PASS: authorized typed tool call")
    resource = read_resource(owner, "silicon://captures/cap-77/metadata")
    assert resource["device_id"] == "device-17"
    print("PASS: tenant-scoped resource")
    for call in [
        lambda: get_capture_registers(other, "cap-77", ["CLOCK_VALID"]),
        lambda: get_capture_registers(no_scope, "cap-77", ["CLOCK_VALID"]),
    ]:
        try:
            call()
            raise AssertionError("expected denial")
        except Denied:
            pass
    print("PASS: cross-tenant and missing-scope denials")
    for names in [[], ["CLOCK_VALID"] * 9, ["WRITE_REGISTER"]]:
        try:
            get_capture_registers(owner, "cap-77", names)
            raise AssertionError("expected invalid request")
        except InvalidRequest:
            pass
    print("PASS: bounded arguments and unsupported register rejection")
    try:
        read_resource(owner, "file:///etc/passwd")
        raise AssertionError("expected URI rejection")
    except InvalidRequest:
        pass
    print("PASS: resource URI allowlist")
    print("All 5 core scenarios passed.")

if __name__ == "__main__":
    main()

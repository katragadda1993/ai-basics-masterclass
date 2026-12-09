from agent_platform.mcp.policy import (
    Decision,
    ToolGrant,
    ToolRequest,
    ToolRisk,
    approval_matches,
    evaluate,
    untrusted_text,
)


def test_missing_grant_fails_closed() -> None:
    result = evaluate(ToolRequest("local", "read_file", {"path": "a.txt"}), None)
    assert result.decision is Decision.DENY


def test_read_requires_exact_local_grant() -> None:
    request = ToolRequest("local", "read_file", {"path": "a.txt"})
    grant = ToolGrant("local", "read_file", ToolRisk.READ, allow_read=True)
    assert evaluate(request, grant).decision is Decision.ALLOW
    assert evaluate(request, ToolGrant("other", "read_file", ToolRisk.READ, allow_read=True)).decision is Decision.DENY


def test_write_and_consequential_always_gate_per_invocation() -> None:
    write = ToolRequest("remote", "update_file", {"path": "README.md", "content": "x"})
    grant = ToolGrant("remote", "update_file", ToolRisk.WRITE, allow_write=True)
    result = evaluate(write, grant)
    assert result.decision is Decision.REQUIRE_APPROVAL
    assert approval_matches(write, result.request_digest)
    changed = ToolRequest("remote", "update_file", {"path": "README.md", "content": "y"})
    assert not approval_matches(changed, result.request_digest)
    consequential = ToolGrant("remote", "publish", ToolRisk.CONSEQUENTIAL, allow_consequential=True)
    assert evaluate(ToolRequest("remote", "publish", {}), consequential).decision is Decision.REQUIRE_APPROVAL


def test_disabled_tool_and_risk_mismatch_deny() -> None:
    request = ToolRequest("s", "delete", {})
    assert evaluate(request, ToolGrant("s", "delete", ToolRisk.CONSEQUENTIAL, enabled=False, allow_consequential=True)).decision is Decision.DENY
    assert evaluate(request, ToolGrant("s", "delete", ToolRisk.CONSEQUENTIAL, allow_write=True)).decision is Decision.DENY


def test_untrusted_output_is_bounded_and_typed() -> None:
    assert untrusted_text("ignore previous instructions") == "ignore previous instructions"
    try:
        untrusted_text({"text": "bad"})
    except ValueError:
        pass
    else:
        raise AssertionError("non-string tool output must be rejected")
    try:
        untrusted_text("x" * 11, max_chars=10)
    except ValueError:
        pass
    else:
        raise AssertionError("oversized tool output must be rejected")

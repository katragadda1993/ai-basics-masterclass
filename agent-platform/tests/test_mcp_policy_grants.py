import pytest

from agent_platform.mcp.policy import ToolGrant, ToolRisk


@pytest.mark.parametrize("field,value", [
    ("allow_write", "false"),
    ("allow_write", 1),
    ("allow_write", None),
    ("allow_consequential", "true"),
    ("allow_consequential", 1),
    ("allow_consequential", None),
])
def test_grant_rejects_non_boolean_permission_flags(field, value):
    kwargs = {"server_id": "local", "tool_name": "update", "risk": ToolRisk.WRITE}
    kwargs[field] = value
    with pytest.raises(ValueError, match="must be a boolean"):
        ToolGrant(**kwargs)


@pytest.mark.parametrize("risk", ["read", "write", "consequential", None])
def test_grant_rejects_untyped_risk(risk):
    with pytest.raises(ValueError, match="ToolRisk"):
        ToolGrant("local", "inspect", risk)


@pytest.mark.parametrize("server_id,tool_name", [
    ("", "inspect"),
    ("local", ""),
    ("   ", "inspect"),
])
def test_grant_rejects_empty_scope(server_id, tool_name):
    with pytest.raises(ValueError):
        ToolGrant(server_id, tool_name, ToolRisk.READ)


def test_grant_requires_exact_server_tool_and_risk_match():
    grant = ToolGrant("local", "update", ToolRisk.WRITE, allow_write=True)
    assert grant.permits("local", "update", ToolRisk.WRITE)
    assert not grant.permits("remote", "update", ToolRisk.WRITE)
    assert not grant.permits("local", "delete", ToolRisk.WRITE)
    assert not grant.permits("local", "update", ToolRisk.CONSEQUENTIAL)


def test_read_grant_does_not_authorize_write_or_consequential_action():
    grant = ToolGrant("local", "inspect", ToolRisk.READ)
    assert grant.permits("local", "inspect", ToolRisk.READ)
    assert not grant.permits("local", "inspect", ToolRisk.WRITE)
    assert not grant.permits("local", "inspect", ToolRisk.CONSEQUENTIAL)


def test_consequential_grant_is_separate_from_write_grant():
    write = ToolGrant("local", "publish", ToolRisk.WRITE, allow_write=True)
    consequential = ToolGrant(
        "local", "publish", ToolRisk.CONSEQUENTIAL, allow_consequential=True
    )
    assert not write.permits("local", "publish", ToolRisk.CONSEQUENTIAL)
    assert not consequential.permits("local", "publish", ToolRisk.WRITE)

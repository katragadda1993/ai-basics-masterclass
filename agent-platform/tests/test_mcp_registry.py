from pathlib import Path

import pytest
from pydantic import ValidationError

from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig


def test_registry_round_trip_and_restrictive_permissions(tmp_path: Path) -> None:
    registry = MCPRegistry(tmp_path / "config" / "servers.json")
    server = MCPServerConfig(
        name="local-test",
        transport="stdio",
        command="python",
        args=("-m", "example_server"),
        env_refs={"API_TOKEN": "AGENT_TEST_TOKEN"},
        allowed_tools=frozenset({"read_status"}),
    )
    registry.upsert(server)
    assert registry.list() == [server]
    assert (registry.path.stat().st_mode & 0o777) == 0o600
    assert "AGENT_TEST_TOKEN" in registry.path.read_text()
    assert "actual-secret" not in registry.path.read_text()


def test_remote_http_requires_tls() -> None:
    with pytest.raises(ValidationError):
        MCPServerConfig(name="remote", transport="streamable_http", endpoint="http://example.com/mcp")


def test_transport_shape_is_checked() -> None:
    config = MCPServerConfig(name="broken", transport="stdio", endpoint="https://example.com/mcp")
    with pytest.raises(ValueError):
        config.validate_transport()


def test_shell_expression_is_rejected() -> None:
    with pytest.raises(ValidationError):
        MCPServerConfig(name="unsafe", transport="stdio", command="python; rm -rf /")

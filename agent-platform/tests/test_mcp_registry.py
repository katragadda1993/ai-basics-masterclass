from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pydantic import ValidationError

from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig


def make_server(name: str) -> MCPServerConfig:
    return MCPServerConfig(
        name=name,
        transport="stdio",
        command="python",
        args=("-m", "example_server"),
        env_refs={"API_TOKEN": "AGENT_TEST_TOKEN"},
        allowed_tools=frozenset({"read_status"}),
    )


def test_registry_round_trip_and_restrictive_permissions(tmp_path: Path) -> None:
    registry = MCPRegistry(tmp_path / "config" / "servers.json")
    server = make_server("local-test")
    registry.upsert(server)
    assert registry.list() == [server]
    assert (registry.path.stat().st_mode & 0o777) == 0o600
    assert (registry.lock_path.stat().st_mode & 0o777) == 0o600
    assert "AGENT_TEST_TOKEN" in registry.path.read_text()
    assert "actual-secret" not in registry.path.read_text()


def test_concurrent_upserts_do_not_lose_updates(tmp_path: Path) -> None:
    registry = MCPRegistry(tmp_path / "servers.json")
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda index: registry.upsert(make_server(f"server-{index}")), range(32)))
    assert {item.name for item in registry.list()} == {f"server-{index}" for index in range(32)}


def test_names_are_case_insensitive_for_upsert_and_remove(tmp_path: Path) -> None:
    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(make_server("Example"))
    registry.upsert(make_server("example"))
    assert len(registry.list()) == 1
    assert registry.list()[0].name == "example"
    registry.remove("EXAMPLE")
    assert registry.list() == []


def test_symlink_registry_is_rejected(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_text("[]")
    link = tmp_path / "servers.json"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="symbolic links"):
        MCPRegistry(link).list()


def test_remote_http_requires_tls() -> None:
    with pytest.raises(ValidationError):
        MCPServerConfig(name="remote", transport="streamable_http", endpoint="http://example.com/mcp")


def test_endpoint_query_and_fragment_are_rejected() -> None:
    with pytest.raises(ValidationError):
        MCPServerConfig(name="remote", transport="streamable_http", endpoint="https://example.com/mcp?token=x")


def test_transport_shape_is_checked() -> None:
    config = MCPServerConfig(name="broken", transport="stdio", endpoint="https://example.com/mcp")
    with pytest.raises(ValueError):
        config.validate_transport()


def test_shell_expression_is_rejected() -> None:
    with pytest.raises(ValidationError):
        MCPServerConfig(name="unsafe", transport="stdio", command="python; rm -rf /")

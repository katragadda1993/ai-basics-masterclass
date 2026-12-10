from pathlib import Path

from fastapi.testclient import TestClient

from agent_platform.api import mcp_routes
from agent_platform.api.app import app
from agent_platform.mcp.registry import MCPRegistry

client = TestClient(app)


def test_mcp_configuration_api_round_trip_is_separate_from_permissions(tmp_path: Path) -> None:
    mcp_routes.registry = MCPRegistry(tmp_path / "servers.json")
    payload = {
        "name": "local-test",
        "transport": "stdio",
        "enabled": False,
        "command": "/usr/bin/python3",
        "args": ["-m", "mock_server"],
        "env_refs": {"API_TOKEN": "LOCAL_API_TOKEN"},
        "allowed_tools": [],
    }
    response = client.put("/v1/mcp/servers/local-test", json=payload)
    assert response.status_code == 200
    assert response.json()["connected"] is False
    assert response.json()["permissions_changed"] is False

    listed = client.get("/v1/mcp/servers")
    assert listed.status_code == 200
    assert listed.json()["servers"][0]["name"] == "local-test"
    assert listed.json()["servers"][0]["env_refs"] == {"API_TOKEN": "LOCAL_API_TOKEN"}

    removed = client.delete("/v1/mcp/servers/LOCAL-TEST")
    assert removed.status_code == 200
    assert client.get("/v1/mcp/servers").json()["servers"] == []


def test_mcp_configuration_api_rejects_name_confusion() -> None:
    payload = {
        "name": "different",
        "transport": "stdio",
        "command": "/usr/bin/python3",
    }
    response = client.put("/v1/mcp/servers/other", json=payload)
    assert response.status_code == 400


def test_mcp_configuration_api_rejects_cross_origin_browser_write(tmp_path: Path) -> None:
    mcp_routes.registry = MCPRegistry(tmp_path / "servers.json")
    payload = {
        "name": "local-test",
        "transport": "stdio",
        "command": "/usr/bin/python3",
    }
    response = client.put(
        "/v1/mcp/servers/local-test",
        json=payload,
        headers={"origin": "http://attacker.example"},
    )
    assert response.status_code == 403
    assert mcp_routes.registry.list() == []


def test_mcp_configuration_api_requires_origin_host_match(tmp_path: Path) -> None:
    mcp_routes.registry = MCPRegistry(tmp_path / "servers.json")
    payload = {
        "name": "local-test",
        "transport": "stdio",
        "command": "/usr/bin/python3",
    }
    response = client.put(
        "/v1/mcp/servers/local-test",
        json=payload,
        headers={"origin": "http://127.0.0.1:8000", "host": "localhost:8000"},
    )
    assert response.status_code == 403
    assert mcp_routes.registry.list() == []


def test_mcp_configuration_api_rejects_same_host_different_origin_port(tmp_path: Path) -> None:
    mcp_routes.registry = MCPRegistry(tmp_path / "servers.json")
    payload = {
        "name": "local-test",
        "transport": "stdio",
        "command": "/usr/bin/python3",
    }
    response = client.put(
        "/v1/mcp/servers/local-test",
        json=payload,
        headers={"origin": "http://127.0.0.1:3000", "host": "127.0.0.1:8000"},
    )
    assert response.status_code == 403
    assert mcp_routes.registry.list() == []


def test_mcp_configuration_api_rejects_origin_with_path_or_credentials(tmp_path: Path) -> None:
    mcp_routes.registry = MCPRegistry(tmp_path / "servers.json")
    payload = {
        "name": "local-test",
        "transport": "stdio",
        "command": "/usr/bin/python3",
    }
    for origin in ("http://127.0.0.1:8000/attacker", "http://user@127.0.0.1:8000"):
        response = client.put(
            "/v1/mcp/servers/local-test",
            json=payload,
            headers={"origin": origin, "host": "127.0.0.1:8000"},
        )
        assert response.status_code == 403
    assert mcp_routes.registry.list() == []


def test_mcp_configuration_api_rejects_non_loopback_peer(tmp_path: Path) -> None:
    mcp_routes.registry = MCPRegistry(tmp_path / "servers.json")
    remote_client = TestClient(app, client=("192.0.2.10", 12345))

    response = remote_client.get("/v1/mcp/servers")

    assert response.status_code == 403
    assert mcp_routes.registry.list() == []


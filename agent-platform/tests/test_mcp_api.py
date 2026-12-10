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

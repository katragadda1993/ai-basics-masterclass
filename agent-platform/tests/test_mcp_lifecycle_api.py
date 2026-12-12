"""FastAPI MCP lifecycle endpoints remain loopback-only and operator-triggered."""
from fastapi.testclient import TestClient

from agent_platform.api.app import app


def test_lifecycle_status_is_available_without_auto_starting_servers() -> None:
    with TestClient(app) as client:
        response = client.get("/v1/mcp/lifecycle/status")
        assert response.status_code == 200
        assert response.json() == {"servers": []}


def test_unknown_server_start_is_rejected_without_spawning_process() -> None:
    with TestClient(app) as client:
        response = client.post("/v1/mcp/lifecycle/servers/not-configured/start")
        assert response.status_code == 409
        assert response.json()["detail"] == "KeyError"
        assert client.get("/v1/mcp/lifecycle/status").json() == {"servers": []}

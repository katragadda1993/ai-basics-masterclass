"""MCP settings page exposes operator lifecycle controls without implying grants."""
from fastapi.testclient import TestClient

from agent_platform.api.app import app


def test_mcp_settings_page_exposes_live_lifecycle_controls() -> None:
    with TestClient(app) as client:
        response = client.get("/mcp")
        assert response.status_code == 200
        page = response.text
        assert "/v1/mcp/lifecycle/status" in page
        assert "/v1/mcp/lifecycle/reconcile" in page
        assert "/v1/mcp/lifecycle/servers/" in page
        assert "does not grant any tool permission" in page
        assert "Refresh live status" in page

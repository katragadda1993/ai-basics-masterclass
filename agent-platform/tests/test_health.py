"""Smoke tests for the initial API boundary."""

from fastapi.testclient import TestClient

from agent_platform.api.app import app

client = TestClient(app)


def test_health_is_local_and_reports_privacy_mode() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"]
    assert payload["privacy_mode"] == "local_only"


def test_openapi_is_available_outside_production() -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200

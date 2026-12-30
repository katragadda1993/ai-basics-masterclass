import pytest

from fastapi.testclient import TestClient
from fastapi import Response

from agent_platform.web.app import create_app, issue_operator_session


def test_factory_health_and_authentication_boundary(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"x" * 32, cookie_secure=False)
    client = TestClient(app)

    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/approvals").status_code == 401
    assert client.get("/api/v1/approvals").status_code == 401
    assert client.get("/api/v1/approvals/csrf").status_code == 401


def test_host_issued_session_can_read_inbox_and_csrf(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"y" * 32, cookie_secure=False)
    client = TestClient(app)

    # Simulates the embedding host calling the helper only after its own login.
    response = Response()
    issue_operator_session(app, response, "operator-1")
    cookie = response.headers["set-cookie"].split(";", 1)[0]
    name, value = cookie.split("=", 1)
    client.cookies.set(name, value)

    assert client.get("/approvals").status_code == 200
    csrf = client.get("/api/v1/approvals/csrf")
    assert csrf.status_code == 200
    assert len(csrf.json()["token"]) == 64


def test_factory_rejects_weak_csrf_secret(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="32 random bytes"):
        create_app(tmp_path / "agent.sqlite3", csrf_secret=b"short")


def test_decision_requires_session_bound_csrf(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"z" * 32, cookie_secure=False)
    client = TestClient(app)
    response = Response()
    issue_operator_session(app, response, "operator-1")
    cookie = response.headers["set-cookie"].split(";", 1)[0]
    name, value = cookie.split("=", 1)
    client.cookies.set(name, value)

    denied = client.post("/api/v1/approvals/approve", json={"ticket": "not-a-ticket"})
    assert denied.status_code == 403

    csrf = client.get("/api/v1/approvals/csrf").json()["token"]
    missing = client.post(
        "/api/v1/approvals/approve",
        json={"ticket": "not-a-ticket"},
        headers={"X-CSRF-Token": csrf},
    )
    assert missing.status_code == 404


def test_app_factory_wires_shared_durable_catalog_epoch(tmp_path):
    database = tmp_path / "shared.sqlite3"
    first = create_app(
        database, csrf_secret=b"a" * 32, cookie_secure=False,
        catalog_deployment_epoch="deployment-2026-12-28",
    )
    second = create_app(
        database, csrf_secret=b"b" * 32, cookie_secure=False,
        catalog_deployment_epoch="deployment-2026-12-28",
    )

    assert first.state.mcp_catalog.state_path == str(database)
    assert second.state.mcp_catalog.state_path == str(database)
    assert first.state.catalog_deployment_epoch == second.state.catalog_deployment_epoch


def test_factory_uses_shared_deployment_epoch_from_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_PLATFORM_CATALOG_DEPLOYMENT_EPOCH", "release-2026-12-28.2")
    database = tmp_path / "shared.sqlite3"
    first = create_app(database, csrf_secret=b"c" * 32, cookie_secure=False)
    second = create_app(database, csrf_secret=b"d" * 32, cookie_secure=False)

    assert first.state.catalog_deployment_epoch == "release-2026-12-28.2"
    assert second.state.catalog_deployment_epoch == "release-2026-12-28.2"
    assert first.state.mcp_catalog.deployment_epoch == "release-2026-12-28.2"
    assert second.state.mcp_catalog.deployment_epoch == "release-2026-12-28.2"


@pytest.mark.asyncio
async def test_factory_composes_registry_with_shared_catalog_and_fails_closed_without_factory(tmp_path):
    from agent_platform.mcp.registry import ServerState
    from agent_platform.mcp.sdk_client import MCPServerConfig

    app = create_app(
        tmp_path / "agent.sqlite3", csrf_secret=b"e" * 32, cookie_secure=False,
    )
    registry = app.state.mcp_registry
    assert registry.catalog is app.state.mcp_catalog

    await registry.register(MCPServerConfig(
        server_id="unconfigured", transport="stdio", command="python3",
        args=("server.py",),
    ))
    with pytest.raises(RuntimeError, match="no MCP connection factory configured"):
        await registry.connect("unconfigured")
    assert await registry.status("unconfigured") is ServerState.FAILED


def test_app_factory_installs_explicit_stdio_policy_factory(tmp_path):
    import sys

    from agent_platform.mcp.stdio_factory import AllowlistedStdioConnectionFactory

    app = create_app(
        tmp_path / "agent.sqlite3",
        csrf_secret=b"f" * 32,
        cookie_secure=False,
        mcp_allowed_commands=frozenset({sys.executable}),
        mcp_workspace_root=tmp_path,
    )

    assert isinstance(
        app.state.mcp_registry._factory,
        AllowlistedStdioConnectionFactory,
    )


def test_app_factory_requires_stdio_policy_arguments_together(tmp_path):
    import sys

    with pytest.raises(ValueError, match="must be configured together"):
        create_app(
            tmp_path / "agent.sqlite3",
            csrf_secret=b"g" * 32,
            mcp_allowed_commands=frozenset({sys.executable}),
        )

@pytest.mark.asyncio
async def test_application_lifespan_closes_registry_on_shutdown(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from agent_platform.mcp.registry import MCPServerRegistry

    closed = []

    async def close_registry(self):
        closed.append(self)

    monkeypatch.setattr(MCPServerRegistry, "close", close_registry)
    app = create_app(
        tmp_path / "agent.sqlite3",
        csrf_secret=b"h" * 32,
        cookie_secure=False,
    )

    with TestClient(app):
        assert app.state.mcp_registry is not None
        assert closed == []

    assert closed == [app.state.mcp_registry]


def test_application_exposes_durable_mcp_configuration_store(tmp_path):
    from agent_platform.mcp.sdk_client import MCPServerConfig

    database = tmp_path / "agent.sqlite3"
    app = create_app(database, csrf_secret=b"j" * 32, cookie_secure=False)
    config = MCPServerConfig(
        server_id="persisted", transport="stdio", command="/usr/bin/python3",
        args=("-m", "example_mcp"),
    )
    app.state.mcp_config_store.put(config, enabled=False)
    loaded = app.state.mcp_config_store.get("persisted")
    assert loaded is not None
    assert loaded.config == config
    assert loaded.enabled is False

@pytest.mark.asyncio
async def test_application_lifespan_starts_and_stops_optional_audit_relay(tmp_path):
    from fastapi.testclient import TestClient
    import threading
    import time

    delivered = []
    observed = threading.Event()

    async def consume(event_id, operation_id, payload):
        delivered.append((event_id, operation_id, payload))
        observed.set()

    app = create_app(
        tmp_path / "agent.sqlite3",
        csrf_secret=b"k" * 32,
        cookie_secure=False,
        mcp_audit_consumer=consume,
    )
    assert app.state.mcp_audit_relay is not None
    import asyncio
    asyncio.run(app.state.mcp_audit_sink({
        "outcome": "succeeded",
        "server_id": "server-a",
        "tool_name": "read",
        "risk": "read",
    }))

    with TestClient(app):
        assert observed.wait(timeout=1.0)

    assert len(delivered) == 1
    assert delivered[0][2]["outcome"] == "succeeded"

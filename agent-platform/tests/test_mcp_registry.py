from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.registry import MCPServerRegistry, ServerState
from agent_platform.mcp.sdk_client import MCPServerConfig


class FakeConnection:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def list_tools(self):
        if self.fail:
            raise RuntimeError("discovery failed")
        return [{
            "name": "list_items",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "description": "List items",
        }]


def config(server_id: str = "local") -> MCPServerConfig:
    return MCPServerConfig(server_id, "stdio", "python3", ("server.py",))


@pytest.mark.asyncio
async def test_registry_connects_discovers_and_caches_tools():
    connection = FakeConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config(), risk_overrides={"list_items": "read"})

    tools = await registry.connect("local")

    assert tools[0]["name"] == "list_items"
    assert (await registry.status("local")) is ServerState.CONNECTED
    assert registry.catalog.find("local", "list_items")["_risk"] == "read"
    await registry.disconnect("local")
    assert connection.closed
    assert (await registry.status("local")) is ServerState.DISCONNECTED


@pytest.mark.asyncio
async def test_registry_rejects_duplicate_server_ids():
    registry = MCPServerRegistry(CatalogCache(), connection_factory=lambda _: FakeConnection())
    await registry.register(config())
    with pytest.raises(ValueError, match="already registered"):
        await registry.register(config())


@pytest.mark.asyncio
async def test_disabled_server_cannot_connect():
    registry = MCPServerRegistry(CatalogCache(), connection_factory=lambda _: FakeConnection())
    await registry.register(config(), enabled=False)
    with pytest.raises(RuntimeError, match="disabled"):
        await registry.connect("local")
    assert (await registry.status("local")) is ServerState.DISABLED


@pytest.mark.asyncio
async def test_failed_discovery_closes_transport_and_marks_failed():
    connection = FakeConnection(fail=True)
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())
    with pytest.raises(RuntimeError, match="discovery failed"):
        await registry.connect("local")
    assert connection.closed
    assert (await registry.status("local")) is ServerState.FAILED


@pytest.mark.asyncio
async def test_disable_closes_connected_server():
    connection = FakeConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())
    await registry.connect("local")
    await registry.set_enabled("local", False)
    assert connection.closed
    assert (await registry.status("local")) is ServerState.DISABLED



@pytest.mark.asyncio
async def test_factory_failure_does_not_leave_registry_connecting():
    def broken_factory(_):
        raise RuntimeError("policy factory unavailable")

    registry = MCPServerRegistry(CatalogCache(), connection_factory=broken_factory)
    await registry.register(config())

    with pytest.raises(RuntimeError, match="policy factory unavailable"):
        await registry.connect("local")

    assert (await registry.status("local")) is ServerState.FAILED


@pytest.mark.asyncio
async def test_discovery_failure_passes_exception_to_context_cleanup():
    class ObservingConnection(FakeConnection):
        def __init__(self):
            super().__init__(fail=True)
            self.exit_exception = None

        async def __aexit__(self, exc_type, exc, tb):
            self.exit_exception = (exc_type, exc)
            await super().__aexit__(exc_type, exc, tb)

    connection = ObservingConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())

    with pytest.raises(RuntimeError, match="discovery failed"):
        await registry.connect("local")

    assert connection.closed
    assert connection.exit_exception[0] is RuntimeError
    assert str(connection.exit_exception[1]) == "discovery failed"
    assert (await registry.status("local")) is ServerState.FAILED



@pytest.mark.asyncio
async def test_reenabling_connected_server_is_idempotent_and_does_not_leak_transport():
    connections = []

    def factory(_):
        connection = FakeConnection()
        connections.append(connection)
        return connection

    registry = MCPServerRegistry(CatalogCache(), connection_factory=factory)
    await registry.register(config())
    await registry.connect("local")

    await registry.set_enabled("local", True)

    assert (await registry.status("local")) is ServerState.CONNECTED
    assert len(connections) == 1
    assert connections[0].closed is False

    # A subsequent connect must reuse the live session, not replace it.
    await registry.connect("local")
    assert len(connections) == 1
    assert connections[0].closed is False

    await registry.disconnect("local")
    assert connections[0].closed is True

@pytest.mark.asyncio
async def test_close_attempts_all_transports_when_one_cleanup_fails():
    class FailingExitConnection(FakeConnection):
        async def __aexit__(self, *exc):
            self.closed = True
            raise RuntimeError("first transport cleanup failed")

    first = FailingExitConnection()
    second = FakeConnection()
    connections = {"first": first, "second": second}

    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda cfg: connections[cfg.server_id]
    )
    await registry.register(config("first"))
    await registry.register(config("second"))
    await registry.connect("first")
    await registry.connect("second")

    with pytest.raises(ExceptionGroup, match="one or more MCP transports failed to close"):
        await registry.close()

    assert first.closed
    assert second.closed
    assert (await registry.status("first")) is ServerState.DISCONNECTED
    assert (await registry.status("second")) is ServerState.DISCONNECTED


def test_catalog_validates_arguments_before_invocation():
    catalog = CatalogCache()
    catalog.update("local", [{
        "name": "write_note",
        "description": "Write a note",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string", "minLength": 1}},
            "required": ["text"],
            "additionalProperties": False,
        },
    }], risk_overrides={"write_note": "consequential"})

    assert catalog.validate_arguments("local", "write_note", {"text": "hello"}) == {
        "text": "hello"
    }
    with pytest.raises(ValueError, match="invalid arguments"):
        catalog.validate_arguments("local", "write_note", {"text": "", "admin": True})
    with pytest.raises(ValueError, match="JSON object"):
        catalog.validate_arguments("local", "write_note", ["hello"])
    with pytest.raises(ValueError, match="unknown MCP tool"):
        catalog.validate_arguments("local", "missing", {})


def test_catalog_argument_validation_does_not_mutate_model_arguments():
    catalog = CatalogCache()
    catalog.update("local", [{
        "name": "read_item",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
    }])
    arguments = {"id": 7}
    validated = catalog.validate_arguments("local", "read_item", arguments)
    assert validated == arguments
    assert validated is not arguments


@pytest.mark.asyncio
async def test_registry_accepts_stateless_http_config_without_legacy_handshake():
    from agent_platform.mcp.stateless_http import StatelessHTTPConfig

    observed = []

    class StatelessManager(FakeConnection):
        async def __aenter__(self):
            observed.append("entered")
            return self

    modern_config = StatelessHTTPConfig(
        server_id="modern-http",
        endpoint="https://mcp.example.test/mcp",
        allowed_hosts=frozenset({"mcp.example.test"}),
    )
    manager = StatelessManager()
    registry = MCPServerRegistry(
        CatalogCache(),
        connection_factory=lambda supplied: (
            observed.append(type(supplied).__name__) or manager
        ),
    )
    await registry.register(
        modern_config, risk_overrides={"list_items": "read"}
    )

    tools = await registry.connect("modern-http")

    assert tools[0]["name"] == "list_items"
    assert observed == ["StatelessHTTPConfig", "entered"]
    assert (await registry.status("modern-http")) is ServerState.CONNECTED
    await registry.disconnect("modern-http")
    assert manager.closed



@pytest.mark.asyncio
async def test_registry_negotiates_stateless_protocol_before_listing_tools():
    observed = []

    class NegotiatingConnection(FakeConnection):
        async def negotiate_protocol(self):
            observed.append("negotiate")
            return "2026-07-28"

        async def list_tools(self):
            observed.append("list_tools")
            return await super().list_tools()

    connection = NegotiatingConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    from agent_platform.mcp.stateless_http import StatelessHTTPConfig
    config = StatelessHTTPConfig(
        server_id="modern",
        endpoint="https://mcp.example.test/mcp",
        allowed_hosts=frozenset({"mcp.example.test"}),
    )
    await registry.register(config, risk_overrides={"list_items": "read"})
    await registry.connect("modern")

    assert observed == ["negotiate", "list_tools"]
    assert (await registry.status("modern")) is ServerState.CONNECTED


@pytest.mark.asyncio
async def test_registry_closes_stateless_transport_when_negotiation_fails():
    class IncompatibleConnection(FakeConnection):
        async def negotiate_protocol(self):
            raise RuntimeError("no mutually supported protocol")

    connection = IncompatibleConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    from agent_platform.mcp.stateless_http import StatelessHTTPConfig
    config = StatelessHTTPConfig(
        server_id="incompatible",
        endpoint="https://mcp.example.test/mcp",
        allowed_hosts=frozenset({"mcp.example.test"}),
    )
    await registry.register(config)

    with pytest.raises(RuntimeError, match="no mutually supported protocol"):
        await registry.connect("incompatible")

    assert connection.closed
    assert (await registry.status("incompatible")) is ServerState.FAILED


@pytest.mark.asyncio
async def test_registry_rejects_registration_after_shutdown():
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: FakeConnection()
    )
    await registry.register(config())
    await registry.close()

    with pytest.raises(RuntimeError, match="shutting down"):
        await registry.register(config("late-server"))

    assert await registry.status("local") is ServerState.DISCONNECTED
    with pytest.raises(KeyError, match="late-server"):
        await registry.status("late-server")


@pytest.mark.asyncio
async def test_registry_close_is_idempotent_after_successful_shutdown():
    connection = FakeConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())
    await registry.connect("local")

    await registry.close()
    await registry.close()

    assert connection.closed
    assert await registry.status("local") is ServerState.DISCONNECTED



@pytest.mark.asyncio
async def test_registry_reconnect_retries_transient_discovery_and_refreshes_catalog():
    created = []

    class TransientFailure(FakeConnection):
        async def list_tools(self):
            if self.fail:
                raise ConnectionError("temporary transport disconnect")
            return await super().list_tools()

    def factory(_):
        connection = TransientFailure(fail=not created)
        created.append(connection)
        return connection

    registry = MCPServerRegistry(CatalogCache(), connection_factory=factory)
    await registry.register(config())

    tools = await registry.reconnect(
        "local", max_attempts=2, base_delay=0, max_delay=0
    )

    assert len(created) == 2
    assert created[0].closed
    assert created[1].closed is False
    assert tools[0]["name"] == "list_items"
    assert await registry.status("local") is ServerState.CONNECTED


@pytest.mark.asyncio
async def test_registry_reconnect_stops_after_bounded_attempts():
    attempts = []

    class TransientFailure(FakeConnection):
        async def list_tools(self):
            raise ConnectionError("temporary transport disconnect")

    def factory(_):
        attempts.append(True)
        return TransientFailure()

    registry = MCPServerRegistry(CatalogCache(), connection_factory=factory)
    await registry.register(config())

    with pytest.raises(ConnectionError, match="temporary transport disconnect"):
        await registry.reconnect(
            "local", max_attempts=3, base_delay=0, max_delay=0
        )

    assert len(attempts) == 3
    assert await registry.status("local") is ServerState.FAILED


@pytest.mark.asyncio
async def test_registry_reconnect_rejects_invalid_retry_policy():
    registry = MCPServerRegistry(CatalogCache(), connection_factory=lambda _: FakeConnection())
    await registry.register(config())

    with pytest.raises(ValueError, match="max_attempts"):
        await registry.reconnect("local", max_attempts=0)
    with pytest.raises(ValueError, match="max_delay"):
        await registry.reconnect("local", base_delay=2, max_delay=1)


@pytest.mark.asyncio
async def test_registry_reconnect_propagates_cancellation_during_backoff(monkeypatch):
    import asyncio

    entered_backoff = asyncio.Event()

    async def blocked_sleep(_delay):
        entered_backoff.set()
        await asyncio.Future()

    monkeypatch.setattr("agent_platform.mcp.registry.asyncio.sleep", blocked_sleep)
    class TransientFailure(FakeConnection):
        async def list_tools(self):
            raise ConnectionError("temporary transport disconnect")

    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: TransientFailure()
    )
    await registry.register(config())

    task = asyncio.create_task(
        registry.reconnect("local", max_attempts=2, base_delay=0.1, max_delay=0.1)
    )
    await entered_backoff.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert await registry.status("local") is ServerState.FAILED


@pytest.mark.asyncio
async def test_registry_cannot_reconnect_existing_server_after_shutdown():
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: FakeConnection()
    )
    await registry.register(config())
    await registry.close()

    with pytest.raises(RuntimeError, match="shutting down"):
        await registry.connect("local")
    with pytest.raises(RuntimeError, match="shutting down"):
        await registry.reconnect("local", max_attempts=1)


@pytest.mark.asyncio
async def test_disabling_disconnected_server_clears_stale_catalog_and_invalidates_epoch():
    catalog = CatalogCache()
    registry = MCPServerRegistry(catalog, connection_factory=lambda _: FakeConnection())
    await registry.register(config("local"))

    catalog.update("local", [{
        "name": "stale_write",
        "description": "Write through an old server catalog",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    }], risk_overrides={"stale_write": "write"})
    old_fingerprint = catalog.fingerprint("local")

    # Simulate a previously cached catalog whose transport is already absent.
    await registry.set_enabled("local", False)

    assert (await registry.status("local")) is ServerState.DISABLED
    assert catalog.get("local") == []
    assert catalog.fingerprint("local") != old_fingerprint
    with pytest.raises(ValueError, match="unknown MCP tool"):
        catalog.validate_arguments("local", "stale_write", {})


@pytest.mark.asyncio
async def test_reconnect_rejects_unbounded_attempt_count_before_disconnect():
    connection = FakeConnection()
    registry = MCPServerRegistry(
        CatalogCache(), connection_factory=lambda _: connection
    )
    await registry.register(config())
    await registry.connect("local")

    with pytest.raises(ValueError, match="between 1 and 10"):
        await registry.reconnect("local", max_attempts=10**9)

    assert connection.closed is False
    assert (await registry.status("local")) is ServerState.CONNECTED

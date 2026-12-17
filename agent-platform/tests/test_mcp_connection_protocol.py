from __future__ import annotations

from typing import Any

from agent_platform.mcp.connection_protocol import (
    MCPConnectionManagerProtocol,
    MCPConnectionProtocol,
)


class InMemoryConnection:
    async def list_tools(self) -> list[Any]:
        return []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        return {"name": name, "arguments": arguments}


class InMemoryManager:
    async def __aenter__(self) -> InMemoryConnection:
        return InMemoryConnection()

    async def __aexit__(self, *exc: Any) -> None:
        return None


def test_in_memory_transport_satisfies_connection_contract() -> None:
    connection = InMemoryConnection()
    manager = InMemoryManager()
    assert isinstance(connection, MCPConnectionProtocol)
    assert isinstance(manager, MCPConnectionManagerProtocol)

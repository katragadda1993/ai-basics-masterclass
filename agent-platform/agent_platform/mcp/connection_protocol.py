from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MCPConnectionProtocol(Protocol):
    """Transport-neutral operations consumed by the registry and policy host.

    Implementations may wrap stdio, Streamable HTTP, or an in-memory test
    transport. Discovery metadata is untrusted; authorization remains in the
    catalog/host and is never delegated to this interface.
    """

    async def list_tools(self) -> list[Any]: ...

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


class MCPConnectionManagerProtocol(Protocol):
    """Async lifecycle handle returned by an application-owned safe factory."""

    async def __aenter__(self) -> MCPConnectionProtocol: ...

    async def __aexit__(self, *exc: Any) -> None: ...


class MCPConnectionFactoryProtocol(Protocol):
    """Factory boundary; implementations must enforce executable/endpoint policy."""

    def __call__(self, config: Any) -> MCPConnectionManagerProtocol: ...

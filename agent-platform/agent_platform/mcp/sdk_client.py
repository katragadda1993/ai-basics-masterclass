from __future__ import annotations
from dataclasses import dataclass
from contextlib import AsyncExitStack
from pathlib import Path
import math
from typing import Any

@dataclass(frozen=True, slots=True)
class MCPServerConfig:
    server_id: str
    transport: str
    command: str
    args: tuple[str, ...] = ()
    cwd: str | None = None
    workspace_root: str | None = None

class MCPConnection:
    """Narrow stdio adapter using the official MCP Python client SDK."""
    def __init__(self, config: MCPServerConfig, *, allowed_commands: frozenset[str],
                 timeout_seconds: float = 15,
                 executable_identity: tuple[int, int] | None = None) -> None:
        if config.transport != "stdio":
            raise ValueError("only stdio is enabled in this adapter")
        if not config.server_id or len(config.server_id) > 128:
            raise ValueError("invalid server ID")
        if config.command not in allowed_commands:
            raise ValueError("MCP command is not allowlisted")
        if not isinstance(config.args, tuple) or len(config.args) > 128:
            raise ValueError("args must be a tuple of at most 128 items")
        if any(not isinstance(x, str) or len(x) > 4096 or "\x00" in x for x in config.args):
            raise ValueError("invalid MCP process argument")
        if sum(len(x.encode()) for x in config.args) > 32768:
            raise ValueError("MCP process arguments exceed 32 KiB")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0
                or timeout_seconds > 300):
            raise ValueError("timeout must be a finite number in (0, 300]")
        self.config = config
        self.timeout_seconds = timeout_seconds
        self.executable_identity = executable_identity
        self._stack: AsyncExitStack | None = None
        self._session: Any = None

    def _working_directory(self) -> str | None:
        root = Path(self.config.workspace_root).resolve() if self.config.workspace_root else None
        cwd = Path(self.config.cwd).resolve() if self.config.cwd else root
        if root is not None and cwd is not None:
            try:
                cwd.relative_to(root)
            except ValueError as exc:
                raise ValueError("MCP working directory escapes configured workspace") from exc
        return str(cwd) if cwd is not None else None

    async def __aenter__(self) -> "MCPConnection":
        import asyncio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        if self.executable_identity is not None:
            try:
                executable_stat = Path(self.config.command).stat()
            except OSError as exc:
                raise RuntimeError("allowlisted MCP executable disappeared before launch") from exc
            if (executable_stat.st_dev, executable_stat.st_ino) != self.executable_identity:
                raise RuntimeError("allowlisted MCP executable changed before launch")
        self._stack = AsyncExitStack()
        await self._stack.__aenter__()
        params = StdioServerParameters(
            command=self.config.command,
            args=list(self.config.args),
            cwd=self._working_directory(),
            # Never inherit the host process environment: it may contain model,
            # cloud, or deployment credentials. Explicit secret references and
            # per-server environment grants are a separate, not-yet-enabled feature.
            env={},
        )
        try:
            read, write = await asyncio.wait_for(
                self._stack.enter_async_context(stdio_client(params)), self.timeout_seconds
            )
            self._session = await asyncio.wait_for(
                self._stack.enter_async_context(ClientSession(read, write)), self.timeout_seconds
            )
            await asyncio.wait_for(self._session.initialize(), self.timeout_seconds)
            return self
        except BaseException:
            await self._stack.__aexit__(None, None, None)
            self._stack = None
            self._session = None
            raise

    async def __aexit__(self, *exc: Any) -> None:
        if self._stack is not None:
            await self._stack.__aexit__(*exc)
        self._session = None
        self._stack = None

    async def list_tools(self) -> list[Any]:
        import asyncio
        if self._session is None:
            raise RuntimeError("MCP connection is not open")
        result = await asyncio.wait_for(self._session.list_tools(), self.timeout_seconds)
        return list(result.tools)

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        import asyncio
        if self._session is None:
            raise RuntimeError("MCP connection is not open")
        return await asyncio.wait_for(
            self._session.call_tool(name, arguments), self.timeout_seconds
        )

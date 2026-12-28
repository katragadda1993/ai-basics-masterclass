from __future__ import annotations

import os
import math
from dataclasses import replace
from pathlib import Path
from typing import Any

from .sdk_client import MCPConnection, MCPServerConfig


class AllowlistedStdioConnectionFactory:
    """Create stdio MCP connections only for explicitly trusted executables.

    The workspace is fixed by the host, not selected by the MCP server or model.
    Environment inheritance is left to the SDK's safe default; callers must not
    place credentials in process-global environment variables.
    """

    def __init__(
        self,
        *,
        allowed_commands: frozenset[str],
        workspace_root: str | Path,
        timeout_seconds: float = 15,
    ) -> None:
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0
                or timeout_seconds > 300):
            raise ValueError("timeout must be a finite number in (0, 300]")
        if not allowed_commands:
            raise ValueError("at least one absolute executable must be allowlisted")
        root = Path(workspace_root).resolve(strict=True)
        if not root.is_dir():
            raise ValueError("workspace_root must be an existing directory")
        normalized: set[str] = set()
        identities: dict[str, tuple[int, int]] = {}
        for command in allowed_commands:
            executable = Path(command)
            if not executable.is_absolute():
                raise ValueError("allowlisted commands must be absolute paths")
            resolved = executable.resolve(strict=True)
            if not resolved.is_file() or not os.access(resolved, os.X_OK):
                raise ValueError("allowlisted command must be an executable file")
            stat = resolved.stat()
            normalized.add(str(resolved))
            identities[str(resolved)] = (stat.st_dev, stat.st_ino)
        self.allowed_commands = frozenset(normalized)
        self._executable_identities = identities
        self.workspace_root = root
        self.timeout_seconds = timeout_seconds

    def __call__(self, config: Any) -> MCPConnection:
        if not isinstance(config, MCPServerConfig):
            raise ValueError("the stdio factory accepts only MCPServerConfig")
        command = str(Path(config.command).resolve(strict=True))
        if command not in self.allowed_commands:
            raise ValueError("MCP executable is not in the host allowlist")
        try:
            current = Path(command).stat()
        except OSError as exc:
            raise ValueError("allowlisted MCP executable is no longer available") from exc
        if (current.st_dev, current.st_ino) != self._executable_identities[command]:
            raise ValueError("allowlisted MCP executable changed after policy initialization")
        if config.workspace_root is not None:
            supplied_root = Path(config.workspace_root).resolve(strict=True)
            if supplied_root != self.workspace_root:
                raise ValueError("MCP workspace differs from the host-scoped workspace")
        scoped = replace(config, command=command, workspace_root=str(self.workspace_root))
        # MCPConnection independently checks cwd containment and argument bounds.
        return MCPConnection(
            scoped,
            allowed_commands=self.allowed_commands,
            timeout_seconds=self.timeout_seconds,
            executable_identity=self._executable_identities[command],
        )

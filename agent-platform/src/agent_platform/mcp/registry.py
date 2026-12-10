"""Local MCP server registry.

Credentials are references to environment variable names, never secret values.
The registry is configuration only: it does not launch servers or grant tool access.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MCPServerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_. -]*$")
    transport: Literal["stdio", "streamable_http"]
    enabled: bool = False
    command: str | None = None
    args: tuple[str, ...] = ()
    endpoint: str | None = None
    env_refs: dict[str, str] = Field(default_factory=dict)
    allowed_tools: frozenset[str] = frozenset()

    @field_validator("env_refs")
    @classmethod
    def validate_env_refs(cls, value: dict[str, str]) -> dict[str, str]:
        for key, ref in value.items():
            if not key.replace("_", "A").isalnum() or not ref.isidentifier():
                raise ValueError("Environment entries must map valid names to environment-variable references")
        return value

    @field_validator("command")
    @classmethod
    def validate_command(cls, value: str | None) -> str | None:
        forbidden = ";|&$><`"
        if value is not None and (
            not value.strip()
            or "\x00" in value
            or any(c in value for c in "\n\r")
            or any(c in value for c in forbidden)
        ):
            raise ValueError("Command must be a single executable, not a shell expression")
        return value

    @field_validator("endpoint")
    @classmethod
    def validate_endpoint(cls, value: str | None) -> str | None:
        if value is None:
            return value
        parsed = urlparse(value)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Endpoint must be an HTTP(S) URL without embedded credentials")
        if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Remote MCP endpoints must use HTTPS")
        return value

    def validate_transport(self) -> None:
        if self.transport == "stdio" and (not self.command or self.endpoint):
            raise ValueError("stdio requires command and forbids endpoint")
        if self.transport == "streamable_http" and (not self.endpoint or self.command or self.args):
            raise ValueError("streamable_http requires endpoint and forbids command/args")


class MCPRegistry:
    """Atomic JSON registry with restrictive permissions and no secret values."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def list(self) -> list[MCPServerConfig]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("MCP registry must contain a JSON array")
        return [MCPServerConfig.model_validate(item) for item in raw]

    def upsert(self, config: MCPServerConfig) -> None:
        config.validate_transport()
        entries = {item.name: item for item in self.list()}
        entries[config.name] = config
        self._write(list(entries.values()))

    def remove(self, name: str) -> None:
        entries = [item for item in self.list() if item.name != name]
        self._write(entries)

    def _write(self, entries: list[MCPServerConfig]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".mcp-registry-", dir=self.path.parent)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump([item.model_dump(mode="json") for item in entries], stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            os.chmod(self.path, 0o600)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

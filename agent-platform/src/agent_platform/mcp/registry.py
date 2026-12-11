"""Local MCP server registry.

Credentials are references to environment variable names, never secret values.
The registry is configuration only: it does not launch servers or grant tool access.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


# These variables can change code loading, executable resolution, or shell startup
# for a child process. MCP profiles may pass application credentials, but must
# not be able to silently replace the runtime or its trust roots.
_DANGEROUS_ENV_KEYS = frozenset({
    "BASH_ENV", "ENV", "GCONV_PATH", "IFS", "LD_PRELOAD",
    "LD_LIBRARY_PATH", "LD_AUDIT", "NODE_OPTIONS", "NODE_PATH",
    "PERL5OPT", "PERL5LIB", "PYTHONHOME", "PYTHONPATH", "RUBYOPT",
    "RUBYLIB", "SHELLOPTS", "CDPATH",
})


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
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", ref):
                raise ValueError("Environment entries must map valid names to environment-variable references")
            if key.upper() in _DANGEROUS_ENV_KEYS or key.upper().startswith(("DYLD_", "LD_")):
                raise ValueError(f"Environment variable {key!r} can alter child-process runtime loading and is not permitted")
        return value

    @field_validator("args")
    @classmethod
    def validate_args(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any("\x00" in arg or "\n" in arg or "\r" in arg for arg in value):
            raise ValueError("Arguments must not contain NUL bytes or line breaks")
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
        if any(ord(char) < 0x20 or char.isspace() for char in value):
            raise ValueError("Endpoint must not contain whitespace or control characters")
        parsed = urlparse(value)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Endpoint must be an HTTP(S) URL without embedded credentials")
        if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Remote MCP endpoints must use HTTPS")
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Endpoint port must be a valid integer from 1 to 65535") from exc
        if port is not None and not 1 <= port <= 65535:
            raise ValueError("Endpoint port must be between 1 and 65535")
        if parsed.query or parsed.fragment:
            raise ValueError("Endpoint must not contain a query string or fragment")
        return value

    def validate_transport(self) -> None:
        if self.transport == "stdio" and (not self.command or self.endpoint):
            raise ValueError("stdio requires command and forbids endpoint")
        if self.transport == "streamable_http" and (not self.endpoint or self.command or self.args):
            raise ValueError("streamable_http requires endpoint and forbids command/args")


class MCPRegistry:
    """Atomic, cross-process serialized JSON registry with restrictive permissions."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock_path = path.with_name(path.name + ".lock")

    @contextmanager
    def _locked(self, *, exclusive: bool) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.is_symlink() or self.lock_path.is_symlink():
            raise ValueError("Registry and lock paths must not be symbolic links")
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            os.fchmod(fd, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _read_unlocked(self) -> list[MCPServerConfig]:
        if not self.path.exists():
            return []
        if self.path.is_symlink():
            raise ValueError("Registry path must not be a symbolic link")
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("MCP registry must contain a JSON array")
        entries = [MCPServerConfig.model_validate(item) for item in raw]
        names = [item.name.casefold() for item in entries]
        if len(names) != len(set(names)):
            raise ValueError("MCP server names must be unique, ignoring case")
        return entries

    def list(self) -> list[MCPServerConfig]:
        with self._locked(exclusive=False):
            return self._read_unlocked()

    def upsert(self, config: MCPServerConfig) -> None:
        config.validate_transport()
        with self._locked(exclusive=True):
            entries = {item.name.casefold(): item for item in self._read_unlocked()}
            entries[config.name.casefold()] = config
            self._write_unlocked(list(entries.values()))

    def remove(self, name: str) -> None:
        with self._locked(exclusive=True):
            entries = [item for item in self._read_unlocked() if item.name.casefold() != name.casefold()]
            self._write_unlocked(entries)

    def _write_unlocked(self, entries: list[MCPServerConfig]) -> None:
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
            directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

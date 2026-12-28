from __future__ import annotations

import sys
from pathlib import Path

import pytest

from agent_platform.mcp.sdk_client import MCPServerConfig
from agent_platform.mcp.stdio_factory import AllowlistedStdioConnectionFactory


def test_factory_builds_connection_with_host_scoped_workspace(tmp_path: Path) -> None:
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=tmp_path,
    )

    connection = factory(MCPServerConfig(
        server_id="local-test",
        transport="stdio",
        command=sys.executable,
        args=("-c", "pass"),
    ))

    assert connection.config.command == str(Path(sys.executable).resolve())
    assert connection.config.workspace_root == str(tmp_path.resolve())
    assert connection._working_directory() == str(tmp_path.resolve())


def test_factory_rejects_unallowlisted_executable(tmp_path: Path) -> None:
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=tmp_path,
    )

    with pytest.raises(ValueError, match="not in the host allowlist"):
        factory(MCPServerConfig(
            server_id="untrusted",
            transport="stdio",
            command="/bin/sh",
        ))


def test_factory_rejects_workspace_override(tmp_path: Path, tmp_path_factory) -> None:
    other = tmp_path_factory.mktemp("other-workspace")
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=tmp_path,
    )

    with pytest.raises(ValueError, match="differs from the host-scoped workspace"):
        factory(MCPServerConfig(
            server_id="workspace-escape",
            transport="stdio",
            command=sys.executable,
            workspace_root=str(other),
        ))


def test_connection_rejects_cwd_outside_host_workspace(tmp_path: Path, tmp_path_factory) -> None:
    other = tmp_path_factory.mktemp("outside")
    factory = AllowlistedStdioConnectionFactory(
        allowed_commands=frozenset({sys.executable}),
        workspace_root=tmp_path,
    )
    connection = factory(MCPServerConfig(
        server_id="cwd-escape",
        transport="stdio",
        command=sys.executable,
        cwd=str(other),
    ))

    with pytest.raises(ValueError, match="escapes configured workspace"):
        connection._working_directory()


def test_factory_requires_absolute_allowlisted_commands(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="absolute paths"):
        AllowlistedStdioConnectionFactory(
            allowed_commands=frozenset({"python3"}),
            workspace_root=tmp_path,
        )

from __future__ import annotations
from pathlib import Path
import math
import pytest
from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig

def test_stdio_configuration_rejects_command_not_allowlisted(tmp_path: Path) -> None:
    config = MCPServerConfig("local", "stdio", "python", ("server.py",), str(tmp_path), str(tmp_path))
    with pytest.raises(ValueError, match="allowlisted"):
        MCPConnection(config, allowed_commands=frozenset({"python3"}))

def test_stdio_configuration_rejects_workspace_escape(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir(); outside.mkdir()
    config = MCPServerConfig("local", "stdio", "python3", (), str(outside), str(root))
    connection = MCPConnection(config, allowed_commands=frozenset({"python3"}))
    with pytest.raises(ValueError, match="escapes"):
        connection._working_directory()

def test_stdio_configuration_rejects_mutable_or_oversized_args(tmp_path: Path) -> None:
    mutable = MCPServerConfig("local", "stdio", "python3", ["-V"], str(tmp_path), str(tmp_path))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="tuple"):
        MCPConnection(mutable, allowed_commands=frozenset({"python3"}))
    many = MCPServerConfig("local", "stdio", "python3", tuple("" for _ in range(129)))
    with pytest.raises(ValueError, match="128"):
        MCPConnection(many, allowed_commands=frozenset({"python3"}))

@pytest.mark.parametrize("timeout", [True, False, 0, -1, 301, math.nan, math.inf, -math.inf, "15", None])
def test_stdio_configuration_rejects_invalid_timeout(tmp_path: Path, timeout: object) -> None:
    config = MCPServerConfig("local", "stdio", "python3")
    with pytest.raises(ValueError, match="finite number"):
        MCPConnection(config, allowed_commands=frozenset({"python3"}), timeout_seconds=timeout)  # type: ignore[arg-type]

@pytest.mark.parametrize("timeout", [0.001, 15, 300])
def test_stdio_configuration_accepts_bounded_finite_timeout(tmp_path: Path, timeout: float) -> None:
    config = MCPServerConfig("local", "stdio", "python3")
    connection = MCPConnection(config, allowed_commands=frozenset({"python3"}), timeout_seconds=timeout)
    assert connection.timeout_seconds == float(timeout)

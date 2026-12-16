from __future__ import annotations

import sys

import pytest

from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig


def test_streamable_http_requires_allowlisted_https_host() -> None:
    config = MCPServerConfig(
        server_id="remote",
        transport="streamable_http",
        endpoint="https://mcp.example.net/mcp",
    )
    with pytest.raises(ValueError, match="allowlist"):
        MCPConnection(config)


def test_streamable_http_rejects_plain_remote_http() -> None:
    config = MCPServerConfig(
        server_id="remote",
        transport="streamable_http",
        endpoint="http://mcp.example.net/mcp",
    )
    with pytest.raises(ValueError, match="loopback"):
        MCPConnection(config, allowed_http_hosts=frozenset({"mcp.example.net"}))


def test_streamable_http_rejects_url_credentials() -> None:
    config = MCPServerConfig(
        server_id="remote",
        transport="streamable_http",
        endpoint="https://user:secret@mcp.example.net/mcp",
    )
    with pytest.raises(ValueError, match="Credentials"):
        MCPConnection(config, allowed_http_hosts=frozenset({"mcp.example.net"}))


def test_stdio_requires_explicit_executable_allowlist(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
    )
    with pytest.raises(ValueError, match="allowlist"):
        MCPConnection(config)


def test_stdio_working_directory_cannot_escape_workspace(tmp_path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(outside),
        workspace_root=str(workspace),
    )
    with pytest.raises(ValueError, match="inside the workspace"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_rejects_invalid_environment_names(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"1INVALID": "value"},
    )
    with pytest.raises(ValueError, match="environment variable"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_config_accepts_explicit_scoped_command(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"MCP_TEST_MODE": "1"},
    )
    connection = MCPConnection(config, allowed_commands=frozenset({sys.executable}))
    assert connection.config.server_id == "local"


def test_loopback_streamable_http_is_allowed_without_public_host_grant() -> None:
    config = MCPServerConfig(
        server_id="local-http",
        transport="streamable_http",
        endpoint="http://127.0.0.1:8000/mcp",
    )
    connection = MCPConnection(config)
    assert connection.config.transport == "streamable_http"



def test_stdio_rejects_non_ascii_environment_names(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"MÉMO": "value"},
    )
    with pytest.raises(ValueError, match="environment variable"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


@pytest.mark.parametrize(
    "key",
    [
        "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "DYLD_INSERT_LIBRARIES",
        "PYTHONPATH", "PYTHONHOME", "NODE_OPTIONS", "BASH_ENV", "ENV",
        "GCONV_PATH", "IFS", "PERL5OPT", "RUBYOPT", "CDPATH",
    ],
)
def test_direct_sdk_config_rejects_runtime_environment_injection(tmp_path, key: str) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={key: "untrusted-value"},
    )
    with pytest.raises(ValueError, match="alter child-process runtime loading"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_accepts_portable_environment_name(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"_MCP_TEST2": "value"},
    )
    connection = MCPConnection(config, allowed_commands=frozenset({sys.executable}))
    assert connection.config.env == {"_MCP_TEST2": "value"}


def test_stdio_rejects_nul_in_arguments(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        args=("valid", "bad\x00argument"),
    )
    with pytest.raises(ValueError, match="NUL"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))



@pytest.mark.parametrize(
    "endpoint",
    [
        "https://mcp.example.net:invalid/mcp",
        "https://mcp.example.net:70000/mcp",
        "https://mcp.example.net/mcp?token=secret",
        "https://mcp.example.net /mcp",
        "https://mcp.example.net/mcp\n",
    ],
)
def test_streamable_http_rejects_malformed_authority_and_query(endpoint: str) -> None:
    config = MCPServerConfig(
        server_id="remote",
        transport="streamable_http",
        endpoint=endpoint,
    )
    with pytest.raises(ValueError):
        MCPConnection(config, allowed_http_hosts=frozenset({"mcp.example.net"}))


@pytest.mark.parametrize("argument", ["bad\nargument", "bad\rargument"])
def test_stdio_rejects_line_breaks_in_arguments(tmp_path, argument: str) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        args=(argument,),
    )
    with pytest.raises(ValueError, match="line breaks"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_rejects_oversized_argument_vector(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        args=("x" * 32_769,),
    )
    with pytest.raises(ValueError, match="32 KiB"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


@pytest.mark.asyncio
async def test_sdk_client_handle_survives_failed_shutdown(monkeypatch) -> None:
    from agent_platform.mcp import sdk_client

    class FlakyClient:
        def __init__(self, target):
            self.attempts = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            self.attempts += 1
            if self.attempts == 1:
                raise OSError("sensitive shutdown detail")

    monkeypatch.setattr(sdk_client, "Client", FlakyClient)
    config = MCPServerConfig(
        server_id="local-http",
        transport="streamable_http",
        endpoint="http://127.0.0.1:8000/mcp",
    )
    connection = MCPConnection(config)
    await connection.__aenter__()
    client = connection._client

    with pytest.raises(OSError):
        await connection.__aexit__(None, None, None)

    assert connection._client is client
    assert client.attempts == 1

    await connection.__aexit__(None, None, None)
    assert connection._client is None
    assert client.attempts == 2



def test_stdio_rejects_too_many_environment_variables(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={f"MCP_VALUE_{index}": "x" for index in range(65)},
    )
    with pytest.raises(ValueError, match="64 variable limit"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_rejects_oversized_environment_value(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"MCP_VALUE": "x" * 16_385},
    )
    with pytest.raises(ValueError, match="value limit"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_rejects_oversized_aggregate_environment(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"MCP_A": "x" * 16_000, "MCP_B": "y" * 16_000, "MCP_C": "z" * 16_000, "MCP_D": "w" * 16_000},
    )
    with pytest.raises(ValueError, match="aggregate limit"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_rejects_non_string_environment_mapping_key(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={1: "value"},
    )
    with pytest.raises(ValueError, match="names must be strings"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_rejects_multibyte_environment_value_over_byte_limit(tmp_path) -> None:
    # 5,462 three-byte UTF-8 characters exceed 16 KiB despite being fewer than 16,384 chars.
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"MCP_LABEL": "€" * 5_462},
    )
    with pytest.raises(ValueError, match="16,384-byte value limit"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_accepts_multibyte_environment_value_at_byte_limit(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        env={"MCP_LABEL": "€" * 5_461},
    )
    connection = MCPConnection(config, allowed_commands=frozenset({sys.executable}))
    assert len(connection.config.env["MCP_LABEL"].encode("utf-8")) == 16_383


@pytest.mark.asyncio
async def test_paginated_discovery_uses_one_deadline_across_all_pages() -> None:
    """A slow server must not multiply the discovery deadline per page."""
    import asyncio
    from types import SimpleNamespace

    class SlowPagedClient:
        def __init__(self) -> None:
            self.pages = 0

        async def list_tools(self, *, cursor: str | None = None) -> SimpleNamespace:
            self.pages += 1
            await asyncio.sleep(0.65)
            return SimpleNamespace(
                tools=[],
                next_cursor="page-2" if cursor is None else None,
            )

    config = MCPServerConfig(
        server_id="local-http",
        transport="streamable_http",
        endpoint="http://127.0.0.1:8000/mcp",
    )
    connection = MCPConnection(config, timeout_seconds=1)
    fake = SlowPagedClient()
    connection._client = fake  # type: ignore[assignment]

    with pytest.raises(TimeoutError):
        await connection.list_tools()

    # The first page completed; the second was interrupted by the original
    # operation deadline rather than receiving a fresh per-page timeout.
    assert fake.pages == 2



@pytest.mark.asyncio
async def test_paginated_discovery_propagates_cancellation_without_fetching_next_page() -> None:
    """Caller cancellation must stop the current page and prevent later page requests."""
    import asyncio
    from types import SimpleNamespace

    started = asyncio.Event()
    cancelled = asyncio.Event()

    class BlockingPagedClient:
        def __init__(self) -> None:
            self.pages = 0

        async def list_tools(self, *, cursor: str | None = None) -> SimpleNamespace:
            self.pages += 1
            if cursor is None:
                return SimpleNamespace(tools=[], next_cursor="page-2")
            started.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                cancelled.set()
                raise

    config = MCPServerConfig(
        server_id="local-http",
        transport="streamable_http",
        endpoint="http://127.0.0.1:8000/mcp",
    )
    connection = MCPConnection(config, timeout_seconds=30)
    fake = BlockingPagedClient()
    connection._client = fake  # type: ignore[assignment]

    operation = asyncio.create_task(connection.list_tools())
    await asyncio.wait_for(started.wait(), timeout=1)
    operation.cancel()

    with pytest.raises(asyncio.CancelledError):
        await operation

    assert cancelled.is_set()
    assert fake.pages == 2


@pytest.mark.asyncio
async def test_paginated_discovery_rejects_repeated_cursor_without_looping() -> None:
    """A broken server must not trap discovery in a repeated-cursor loop."""
    from types import SimpleNamespace

    class RepeatingCursorClient:
        def __init__(self) -> None:
            self.pages = 0

        async def list_tools(self, *, cursor: str | None = None) -> SimpleNamespace:
            self.pages += 1
            return SimpleNamespace(tools=[], next_cursor="same-cursor")

    config = MCPServerConfig(
        server_id="local-http",
        transport="streamable_http",
        endpoint="http://127.0.0.1:8000/mcp",
    )
    connection = MCPConnection(config, timeout_seconds=5)
    fake = RepeatingCursorClient()
    connection._client = fake  # type: ignore[assignment]

    with pytest.raises(RuntimeError, match="repeated a pagination cursor"):
        await connection.list_tools()

    # The first occurrence is followed by one repeated occurrence; no third
    # request is made with a cursor that the server has already returned.
    assert fake.pages == 2


@pytest.mark.parametrize("target_kind", ["directory", "non_executable_file"])
def test_stdio_rejects_non_executable_targets(tmp_path, target_kind: str) -> None:
    if target_kind == "directory":
        target = tmp_path / "not-an-executable"
        target.mkdir()
    else:
        target = tmp_path / "not-executable"
        target.write_text("plain text", encoding="utf-8")
        target.chmod(0o600)

    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=str(target),
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
    )
    with pytest.raises(ValueError, match="executable regular file"):
        MCPConnection(config, allowed_commands=frozenset({str(target)}))


@pytest.mark.asyncio
async def test_stdio_mock_server_discovers_calls_and_reconnects(tmp_path) -> None:
    """Exercise the real SDK subprocess transport without external credentials."""
    import shutil
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "stdio_mcp_server.py"
    server_script = tmp_path / "stdio_mcp_server.py"
    shutil.copyfile(fixture, server_script)

    config = MCPServerConfig(
        server_id="local-fixture",
        transport="stdio",
        command=sys.executable,
        args=(str(server_script),),
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
    )

    # A fresh connection is required after process exit; this verifies that
    # discovery and tool execution work across two independent lifecycles.
    for _ in range(2):
        connection = MCPConnection(
            config,
            allowed_commands=frozenset({sys.executable}),
            timeout_seconds=15,
        )
        async with connection:
            tools = await connection.list_tools()
            assert [tool["name"] for tool in tools] == ["echo"]
            result = await connection.call_tool("echo", {"message": "hello"})
            assert result["isError"] is False
            assert any(
                item.get("text") == "echo:hello"
                for item in result["content"]
                if isinstance(item, dict)
            )


def test_stdio_rejects_excessive_argument_count(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        args=tuple("" for _ in range(129)),
    )
    with pytest.raises(ValueError, match="128-argument limit"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))


def test_stdio_requires_immutable_argument_tuple(tmp_path) -> None:
    config = MCPServerConfig(
        server_id="local",
        transport="stdio",
        command=sys.executable,
        cwd=str(tmp_path),
        workspace_root=str(tmp_path),
        args=["--version"],
    )
    with pytest.raises(ValueError, match="immutable tuple"):
        MCPConnection(config, allowed_commands=frozenset({sys.executable}))

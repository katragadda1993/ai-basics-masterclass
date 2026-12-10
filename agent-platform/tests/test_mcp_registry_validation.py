"""Regression tests for strict declarative MCP profile validation."""
import pytest
from pydantic import ValidationError

from agent_platform.mcp.registry import MCPServerConfig


def make_stdio(**overrides: object) -> MCPServerConfig:
    values: dict[str, object] = {
        "name": "local-test",
        "transport": "stdio",
        "command": "/usr/bin/python3",
        "args": ("-m", "example_server"),
    }
    values.update(overrides)
    return MCPServerConfig.model_validate(values)


@pytest.mark.parametrize(
    "env_refs",
    [
        {"TOKENé": "SERVICE_TOKEN"},
        {"TOKEN": "SERVICE-TOKEN"},
        {"1TOKEN": "SERVICE_TOKEN"},
    ],
)
def test_rejects_non_portable_environment_reference_names(env_refs: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        make_stdio(env_refs=env_refs)


def test_accepts_underscore_prefixed_environment_reference() -> None:
    config = make_stdio(env_refs={"_SERVICE_TOKEN": "_AGENT_SERVICE_TOKEN"})
    assert config.env_refs == {"_SERVICE_TOKEN": "_AGENT_SERVICE_TOKEN"}


@pytest.mark.parametrize("argument", ["bad\x00arg", "line\nbreak", "line\rbreak"])
def test_rejects_control_characters_in_stdio_arguments(argument: str) -> None:
    with pytest.raises(ValidationError):
        make_stdio(args=(argument,))


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://example.test:bad/mcp",
        "https://example.test:70000/mcp",
        "https://example.test /mcp",
        "https://example.test/mcp\n",
    ],
)
def test_rejects_malformed_http_endpoint(endpoint: str) -> None:
    with pytest.raises(ValidationError):
        MCPServerConfig.model_validate(
            {"name": "remote", "transport": "streamable_http", "endpoint": endpoint}
        )


def test_accepts_valid_loopback_http_endpoint() -> None:
    config = MCPServerConfig.model_validate(
        {"name": "local-http", "transport": "streamable_http", "endpoint": "http://127.0.0.1:8765/mcp"}
    )
    config.validate_transport()

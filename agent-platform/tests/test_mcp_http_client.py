from __future__ import annotations

from dataclasses import FrozenInstanceError
import pytest

from agent_platform.mcp.connection_protocol import MCPConnectionProtocol
from agent_platform.mcp.http_client import MCPHTTPConnection, MCPHTTPServerConfig, validate_http_endpoint


def config(**overrides):
    values = {
        "server_id": "remote-docs",
        "endpoint": "https://10.20.30.40/mcp",
        "allowed_hosts": frozenset({"10.20.30.40"}),
    }
    values.update(overrides)
    return MCPHTTPServerConfig(**values)


def test_rejects_dns_name_even_with_exact_host_grant_without_pinned_egress():
    with pytest.raises(ValueError, match="connection-time DNS pinning"):
        validate_http_endpoint(config(
            endpoint="https://mcp.example.test/mcp",
            allowed_hosts=frozenset({"mcp.example.test"}),
        ))


@pytest.mark.parametrize("endpoint", [
    "http://mcp.example.test/mcp",
    "https://user:password@mcp.example.test/mcp",
    "https://mcp.example.test/mcp?token=secret",
    "https://mcp.example.test/mcp#fragment",
    "file:///etc/passwd",
    "//mcp.example.test/mcp",
])
def test_rejects_unsafe_endpoint_forms(endpoint):
    with pytest.raises(ValueError):
        validate_http_endpoint(config(endpoint=endpoint))


def test_requires_exact_host_allowlist():
    with pytest.raises(ValueError, match="allowlisted"):
        validate_http_endpoint(config(endpoint="https://evil.example.test/mcp"))


@pytest.mark.parametrize("endpoint", [
    "http://127.0.0.1:8000/mcp",
    "http://[::1]:8000/mcp",
])
def test_allows_literal_loopback_http_for_local_mock_servers(endpoint):
    host = "127.0.0.1" if "127.0.0.1" in endpoint else "::1"
    assert validate_http_endpoint(config(endpoint=endpoint, allowed_hosts=frozenset({host}))) == endpoint


def test_rejects_non_loopback_cleartext_even_when_allowlisted():
    with pytest.raises(ValueError, match="loopback"):
        validate_http_endpoint(config(
            endpoint="http://192.0.2.10/mcp",
            allowed_hosts=frozenset({"192.0.2.10"}),
        ))


@pytest.mark.parametrize("host", [
    "169.254.169.254",
    "224.0.0.1",
    "0.0.0.0",
    "255.255.255.255",
    "::",
    "ff02::1",
])
def test_rejects_special_use_ip_literals_even_when_allowlisted(host):
    endpoint = f"https://[{host}]/mcp" if ":" in host else f"https://{host}/mcp"
    with pytest.raises(ValueError, match="special-use"):
        validate_http_endpoint(config(endpoint=endpoint, allowed_hosts=frozenset({host})))


def test_rejects_https_loopback_even_when_allowlisted():
    with pytest.raises(ValueError, match="special-use"):
        validate_http_endpoint(config(
            endpoint="https://127.0.0.1/mcp",
            allowed_hosts=frozenset({"127.0.0.1"}),
        ))


def test_allows_explicitly_allowlisted_private_https_service():
    endpoint = "https://10.20.30.40/mcp"
    assert validate_http_endpoint(config(
        endpoint=endpoint, allowed_hosts=frozenset({"10.20.30.40"})
    )) == endpoint


def test_bounds_timeouts_and_rejects_header_injection():
    with pytest.raises(ValueError, match="timeout"):
        validate_http_endpoint(config(timeout_seconds=301))
    with pytest.raises(ValueError, match="header"):
        validate_http_endpoint(config(headers={"X-Test": "ok\r\nAuthorization: evil"}))


def test_secret_headers_are_not_exposed_in_config_repr():
    cfg = config(headers={"Authorization": "Bearer never-print-this"})
    assert "never-print-this" not in repr(cfg)


def test_http_adapter_satisfies_transport_neutral_contract():
    connection = MCPHTTPConnection(config(
        endpoint="https://10.20.30.40/mcp",
        allowed_hosts=frozenset({"10.20.30.40"}),
    ))
    assert isinstance(connection, MCPConnectionProtocol)


def test_accepts_allowlisted_private_ip_endpoint_without_explicit_path():
    endpoint = "https://10.20.30.40"
    assert validate_http_endpoint(config(
        endpoint=endpoint, allowed_hosts=frozenset({"10.20.30.40"})
    )) == endpoint


def test_http_client_declares_its_actual_legacy_protocol_version():
    from agent_platform.mcp.http_client import SDK_V1_PROTOCOL_VERSION

    assert SDK_V1_PROTOCOL_VERSION == "2025-11-25"
    assert validate_http_endpoint(config(protocol_version=SDK_V1_PROTOCOL_VERSION))


def test_http_client_rejects_stateless_2026_protocol_instead_of_mislabeling_sdk_v1():
    with pytest.raises(ValueError, match="unsupported MCP protocol version"):
        validate_http_endpoint(config(protocol_version="2026-07-28"))

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mcp_sdk_pin_matches_published_v1_maintenance_release() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pin = next(item for item in project["project"]["dependencies"] if item.startswith("mcp=="))
    assert pin == "mcp==1.30.0"


def test_mcp_sdk_pin_matches_declared_legacy_adapter() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pin = next(item for item in project["project"]["dependencies"] if item.startswith("mcp=="))
    compatibility = (ROOT / "docs" / "MCP_PROTOCOL_COMPATIBILITY.md").read_text(encoding="utf-8")
    assert f"SDK `{pin}`" in compatibility
    assert "2025-11-25" in compatibility
    assert "v2.4.1" in compatibility
    assert "mcp==1.30.1" not in compatibility

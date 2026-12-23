from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mcp_sdk_pin_is_a_published_v1_maintenance_release() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pin = next(item for item in project["project"]["dependencies"] if item.startswith("mcp=="))
    assert pin == "mcp==1.30.0"


def test_mcp_compatibility_document_matches_sdk_pin_and_protocol() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pin = next(item for item in project["project"]["dependencies"] if item.startswith("mcp=="))
    doc = (ROOT / "docs" / "MCP_PROTOCOL_COMPATIBILITY.md").read_text(encoding="utf-8")
    assert f"SDK `{pin}`" in doc
    assert "2025-11-25" in doc
    assert "2026-07-28" in doc
    assert "v2.4.1" in doc
    assert "mcp==1.30.1" not in doc

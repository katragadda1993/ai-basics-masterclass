from __future__ import annotations

import re
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_mcp_sdk_pin_matches_compatibility_document() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = project["project"]["dependencies"]
    pin = next(item for item in dependencies if item.startswith("mcp=="))
    version = pin.removeprefix("mcp==")

    document = (ROOT / "docs" / "MCP_PROTOCOL_COMPATIBILITY.md").read_text(
        encoding="utf-8"
    )

    assert f"SDK `mcp=={version}`" in document
    assert f"**mcp=={version}**" in document
    assert pin == "mcp==1.30.0"
    assert not re.search(r"mcp==1[.]30[.]1\\b", document)


def test_compatibility_document_distinguishes_sdk_and_protocol_versions() -> None:
    document = (ROOT / "docs" / "MCP_PROTOCOL_COMPATIBILITY.md").read_text(
        encoding="utf-8"
    )

    assert "2025-11-25" in document
    assert "2026-07-28" in document
    assert "SDK package version and negotiated MCP protocol version" in document
    assert "v2.4.1" in document

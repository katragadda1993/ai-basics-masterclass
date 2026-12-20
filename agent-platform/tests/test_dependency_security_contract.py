from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _dependencies(path: Path) -> dict[str, str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        item.split("==", 1)[0]: item.split("==", 1)[1]
        for item in data["project"]["dependencies"]
        if "==" in item
    }


def test_production_mcp_sdk_pin_includes_cross_origin_redirect_fix():
    # GHSA-5h93-6whr-6q8j: older SDKs could forward custom headers and
    # request bodies to a cross-origin redirect target.
    version = _dependencies(ROOT / "pyproject.toml")["mcp"]
    assert tuple(map(int, version.split("."))) >= (1, 30, 0)


def test_experimental_mcp_v2_pin_includes_cross_origin_redirect_fix():
    version = _dependencies(ROOT / "experiments" / "mcp-sdk-v2" / "pyproject.toml")["mcp"]
    assert tuple(map(int, version.split("."))) >= (2, 2, 0)

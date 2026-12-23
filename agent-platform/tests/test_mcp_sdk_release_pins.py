from __future__ import annotations

import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _dependencies(path: Path) -> dict[str, str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entries = data["project"]["dependencies"]
    return {entry.split("==", 1)[0]: entry for entry in entries}


def test_production_mcp_adapter_stays_on_verified_v1_release() -> None:
    dependencies = _dependencies(ROOT / "pyproject.toml")
    assert dependencies["mcp"] == "mcp==1.30.0"


def test_isolated_sdk_v2_probe_uses_current_stable_release() -> None:
    path = ROOT / "experiments" / "mcp-sdk-v2" / "pyproject.toml"
    dependencies = _dependencies(path)
    assert dependencies["mcp"] == "mcp==2.4.1"

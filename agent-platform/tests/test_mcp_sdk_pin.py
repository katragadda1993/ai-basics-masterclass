from pathlib import Path
import tomllib


def test_mcp_sdk_pin_is_verified_v1_maintenance_release() -> None:
    project = tomllib.loads(
        (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )
    mcp_requirements = [
        requirement
        for requirement in project["project"]["dependencies"]
        if requirement.split("=", 1)[0].strip() == "mcp"
    ]
    assert mcp_requirements == ["mcp==1.30.0"]

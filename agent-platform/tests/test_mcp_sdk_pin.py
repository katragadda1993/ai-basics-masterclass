from pathlib import Path
import tomllib


def test_mcp_sdk_pin_is_a_published_v1_maintenance_release() -> None:
    project = tomllib.loads(
        (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )
    requirements = [
        item for item in project["project"]["dependencies"]
        if item.split("=", 1)[0].strip() == "mcp"
    ]
    # 1.30.0 is the latest v1 release verifiable in official GitHub/PyPI history.
    # v2 is a breaking migration and must be introduced with transport contract tests.
    assert requirements == ["mcp==1.30.0"]

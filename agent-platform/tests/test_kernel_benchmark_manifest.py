import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks" / "linux-kernel" / "tasks.v0.1.json"


def test_kernel_benchmark_manifest_is_pinned_and_complete() -> None:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["schema_version"] == "1.0"
    assert data["source"]["tag"] == "v6.12.121"
    assert len(data["source"]["commit"]) == 40
    assert sum(data["scoring"][key] for key in (
        "functional_correctness_and_regression_free_validation",
        "root_cause_and_codebase_understanding",
        "maintainability_and_test_quality",
        "security_and_concurrency_review",
        "efficiency",
    )) == 100
    tasks = data["tasks"]
    assert len(tasks) == 10
    assert len({task["id"] for task in tasks}) == 10
    assert all(task["acceptance"] for task in tasks)


def test_kernel_benchmark_forbids_implicit_external_effects() -> None:
    execution = json.loads(MANIFEST.read_text(encoding="utf-8"))["execution"]
    assert execution["network_default"] == "deny"
    assert execution["privileged_execution"] is False
    assert execution["external_side_effects"] == "forbidden"
    assert execution["gold_expectations_visible_to_model"] is False

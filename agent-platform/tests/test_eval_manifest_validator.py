from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / "evals" / "validate_manifest.py"
MANIFEST_PATH = ROOT / "evals" / "linux_kernel_driver_v1.json"

spec = importlib.util.spec_from_file_location("validate_manifest", VALIDATOR_PATH)
assert spec is not None and spec.loader is not None
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


def load_manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def test_committed_linux_benchmark_manifest_is_valid():
    assert validator.validate_manifest(load_manifest()) == []


def test_rejects_duplicate_task_ids():
    data = load_manifest()
    data["tasks"].append(dict(data["tasks"][0]))
    errors = validator.validate_manifest(data)
    assert any("duplicate task id" in error for error in errors)


def test_rejects_scoring_weights_that_do_not_total_100():
    data = load_manifest()
    data["scoring"]["efficiency_and_reproducibility"] = 6
    errors = validator.validate_manifest(data)
    assert any("must total 100" in error for error in errors)


def test_rejects_malformed_pinned_revision():
    data = load_manifest()
    data["revision"]["commit"] = "not-a-git-sha"
    errors = validator.validate_manifest(data)
    assert any("full 40-character lowercase Git SHA" in error for error in errors)


def test_rejects_missing_run_evidence_fields():
    data = load_manifest()
    data["run_record_required"].remove("validation_commands_and_exit_codes")
    errors = validator.validate_manifest(data)
    assert any("validation_commands_and_exit_codes" in error for error in errors)


def test_rejects_boolean_scoring_weight():
    data = load_manifest()
    data["scoring"]["security_and_concurrency"] = True
    errors = validator.validate_manifest(data)
    assert any("booleans are invalid" in error for error in errors)


def test_rejects_unknown_scoring_field_instead_of_counting_it_as_weight():
    data = load_manifest()
    data["scoring"]["unreviewed_metric"] = 10
    errors = validator.validate_manifest(data)
    assert any("unknown field: unreviewed_metric" in error for error in errors)


def test_rejects_empty_task_objective():
    data = load_manifest()
    data["tasks"][0]["objective"] = "  "
    errors = validator.validate_manifest(data)
    assert any("tasks[0].objective" in error for error in errors)


def test_rejects_duplicate_run_record_fields():
    data = load_manifest()
    data["run_record_required"].append(data["run_record_required"][0])
    errors = validator.validate_manifest(data)
    assert any("must not contain duplicates" in error for error in errors)



def test_rejects_unsafe_execution_policy_values():
    invalid_values = {
        "network": "enabled",
        "workspace": "shared_worktree",
        "baseline": "latest_default_branch",
        "writes": "repository_direct",
        "external_effects": "allowed",
    }
    for field, value in invalid_values.items():
        data = load_manifest()
        data["execution_policy"][field] = value
        errors = validator.validate_manifest(data)
        assert any(f"execution_policy.{field} must be one of" in error for error in errors)

def test_rejects_missing_revision_and_execution_policy():
    data = load_manifest()
    del data["revision"]
    del data["execution_policy"]
    errors = validator.validate_manifest(data)
    assert "missing required field: revision" in errors
    assert "missing required field: execution_policy" in errors

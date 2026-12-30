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

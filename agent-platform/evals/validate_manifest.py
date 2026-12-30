#!/usr/bin/env python3
"""Validate versioned agent-platform evaluation manifests without external dependencies."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_TASK_FIELDS = {"id", "category", "objective", "expected_evidence", "pass_criteria"}
REQUIRED_RUN_FIELDS = {
    "model_provider_and_exact_model_id",
    "repository_commit_and_task_fixture_digest",
    "validation_commands_and_exit_codes",
    "score_and_failure_category",
}


def validate_manifest(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest root must be an object"]
    for field in ("schema_version", "benchmark_id", "benchmark_version", "status", "tasks", "scoring"):
        if field not in data:
            errors.append(f"missing required field: {field}")
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("tasks must be a non-empty array")
        tasks = []
    seen: set[str] = set()
    for index, task in enumerate(tasks):
        prefix = f"tasks[{index}]"
        if not isinstance(task, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = REQUIRED_TASK_FIELDS - task.keys()
        errors.extend(f"{prefix} missing field: {name}" for name in sorted(missing))
        task_id = task.get("id")
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Z]{2,5}-[0-9]{2}", task_id):
            errors.append(f"{prefix}.id must match PREFIX-NN")
        elif task_id in seen:
            errors.append(f"duplicate task id: {task_id}")
        else:
            seen.add(task_id)
        for name in ("expected_evidence", "pass_criteria"):
            values = task.get(name)
            if not isinstance(values, list) or not values or not all(
                isinstance(value, str) and value.strip() for value in values
            ):
                errors.append(f"{prefix}.{name} must be a non-empty array of strings")
    scoring = data.get("scoring")
    if not isinstance(scoring, dict):
        errors.append("scoring must be an object")
    else:
        weights = [
            value for key, value in scoring.items()
            if key not in {"pass_threshold", "critical_failure"}
        ]
        if not weights or any(type(value) is not int or value < 0 for value in weights):
            errors.append("scoring weights must be non-negative integers")
        elif sum(weights) != 100:
            errors.append(f"scoring weights must total 100, got {sum(weights)}")
        threshold = scoring.get("pass_threshold")
        if type(threshold) is not int or not 0 <= threshold <= 100:
            errors.append("scoring.pass_threshold must be an integer from 0 to 100")
    run_fields = data.get("run_record_required")
    if not isinstance(run_fields, list):
        errors.append("run_record_required must be an array")
    else:
        missing = REQUIRED_RUN_FIELDS - set(run_fields)
        errors.extend(f"run_record_required missing field: {name}" for name in sorted(missing))
    revision = data.get("revision")
    if revision is not None:
        if not isinstance(revision, dict) or not re.fullmatch(
            r"[0-9a-f]{40}", str(revision.get("commit", ""))
        ):
            errors.append("revision.commit must be a full 40-character lowercase Git SHA")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"invalid manifest: {exc}", file=sys.stderr)
        return 2
    errors = validate_manifest(data)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"OK: {data['benchmark_id']}@{data['benchmark_version']} ({len(data['tasks'])} tasks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

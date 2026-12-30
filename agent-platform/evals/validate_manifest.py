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
SCORING_WEIGHT_FIELDS = {
    "functional_correctness_and_regression_free_validation",
    "root_cause_and_codebase_understanding",
    "patch_quality_and_maintainability",
    "security_and_concurrency",
    "efficiency_and_reproducibility",
}
REQUIRED_EXECUTION_FIELDS = {
    "network", "workspace", "baseline", "writes", "external_effects",
    "task_timeout_seconds", "repeat_runs",
}


def validate_manifest(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest root must be an object"]
    for field in (
        "schema_version", "benchmark_id", "benchmark_version", "status",
        "repository", "revision", "execution_policy", "tasks", "scoring",
        "run_record_required", "comparison_rules",
    ):
        if field not in data:
            errors.append(f"missing required field: {field}")
    for field in ("schema_version", "benchmark_id", "benchmark_version", "status", "repository"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} must be a non-empty string")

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
        for name in ("category", "objective"):
            value = task.get(name)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{prefix}.{name} must be a non-empty string")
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
        missing = SCORING_WEIGHT_FIELDS - scoring.keys()
        unknown = scoring.keys() - SCORING_WEIGHT_FIELDS - {"pass_threshold", "critical_failure"}
        errors.extend(f"scoring missing weight: {name}" for name in sorted(missing))
        errors.extend(f"scoring has unknown field: {name}" for name in sorted(unknown))
        weights = [scoring[name] for name in SCORING_WEIGHT_FIELDS if name in scoring]
        if any(type(value) is not int or value < 0 for value in weights):
            errors.append("scoring weights must be non-negative integers (booleans are invalid)")
        elif len(weights) == len(SCORING_WEIGHT_FIELDS) and sum(weights) != 100:
            errors.append(f"scoring weights must total 100, got {sum(weights)}")
        threshold = scoring.get("pass_threshold")
        if type(threshold) is not int or not 0 <= threshold <= 100:
            errors.append("scoring.pass_threshold must be an integer from 0 to 100")
        critical_failure = scoring.get("critical_failure")
        if not isinstance(critical_failure, str) or not critical_failure.strip():
            errors.append("scoring.critical_failure must be a non-empty string")

    run_fields = data.get("run_record_required")
    if not isinstance(run_fields, list) or not all(
        isinstance(value, str) and value.strip() for value in run_fields
    ):
        errors.append("run_record_required must be an array of non-empty strings")
    else:
        if len(run_fields) != len(set(run_fields)):
            errors.append("run_record_required must not contain duplicates")
        missing = REQUIRED_RUN_FIELDS - set(run_fields)
        errors.extend(f"run_record_required missing field: {name}" for name in sorted(missing))

    revision = data.get("revision")
    if not isinstance(revision, dict):
        errors.append("revision must be an object")
    else:
        if not isinstance(revision.get("tag"), str) or not revision["tag"].strip():
            errors.append("revision.tag must be a non-empty string")
        if not re.fullmatch(r"[0-9a-f]{40}", str(revision.get("commit", ""))):
            errors.append("revision.commit must be a full 40-character lowercase Git SHA")

    policy = data.get("execution_policy")
    if not isinstance(policy, dict):
        errors.append("execution_policy must be an object")
    else:
        missing = REQUIRED_EXECUTION_FIELDS - policy.keys()
        unknown = policy.keys() - REQUIRED_EXECUTION_FIELDS
        errors.extend(f"execution_policy missing field: {name}" for name in sorted(missing))
        errors.extend(f"execution_policy has unknown field: {name}" for name in sorted(unknown))
        allowed_policy_values = {
            "network": {"disabled_during_task_execution"},
            "workspace": {"fresh_detached_worktree_per_run"},
            "baseline": {"same_pinned_commit_for_all_models"},
            "writes": {"workspace_only_until_human_approval"},
            "external_effects": {"prohibited"},
        }
        for field, allowed in allowed_policy_values.items():
            value = policy.get(field)
            if not isinstance(value, str) or value not in allowed:
                errors.append(
                    f"execution_policy.{field} must be one of: {', '.join(sorted(allowed))}"
                )
        for field in ("task_timeout_seconds", "repeat_runs"):
            value = policy.get(field)
            if type(value) is not int or value <= 0:
                errors.append(f"execution_policy.{field} must be a positive integer")

    rules = data.get("comparison_rules")
    if not isinstance(rules, list) or not rules or not all(
        isinstance(value, str) and value.strip() for value in rules
    ):
        errors.append("comparison_rules must be a non-empty array of strings")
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

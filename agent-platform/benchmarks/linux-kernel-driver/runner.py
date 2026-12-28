#!/usr/bin/env python3
"""Offline, fail-closed preparation tool for the Linux kernel/driver benchmark v1.

This tool never clones, fetches, executes task-supplied commands, or commits changes.
It validates the immutable benchmark manifest and creates disposable Git worktrees
from an already-present local checkout.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

EXPECTED_IDS = [f"LKD-{n:02d}" for n in range(1, 11)]
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
PINNED_COMMIT = "68322516d3972657bbf338e17fd1dcad276aa2ad"
REQUIRED_WEIGHTS = {"functional_correctness", "regression_free_validation", "code_understanding_and_root_cause", "maintainability_and_api_contracts", "security_and_concurrency", "efficiency_and_human_intervention"}


class BenchmarkError(Exception):
    """A safe, actionable benchmark setup error."""


def execution_safety_metadata() -> dict[str, str]:
    """Describe runner guarantees without claiming OS sandbox enforcement."""
    return {
        "network": "not_enforced_by_runner",
        "external_writes": "not_permitted",
    }


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchmarkError(f"Cannot read benchmark manifest: {exc}") from exc
    if not isinstance(data, dict) or data.get("benchmark_id") != "linux-kernel-driver-v1":
        raise BenchmarkError("Unexpected benchmark_id; expected linux-kernel-driver-v1")
    if data.get("schema_version") != "1.0.0":
        raise BenchmarkError("Unsupported manifest schema_version")
    source = data.get("source")
    if not isinstance(source, dict) or not SHA_RE.fullmatch(str(source.get("commit", ""))):
        raise BenchmarkError("source.commit must be a full 40-character lowercase Git SHA")
    if source["commit"] != PINNED_COMMIT:
        raise BenchmarkError("source.commit differs from the benchmark immutable pinned commit")
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or any(not isinstance(task, dict) for task in tasks):
        raise BenchmarkError("tasks must be an array of task objects")
    ids = [task.get("id") for task in tasks]
    if ids != EXPECTED_IDS:
        raise BenchmarkError("tasks must contain ordered IDs: " + ", ".join(EXPECTED_IDS))
    required_task_keys = {"id", "area", "mode", "prompt", "acceptance", "failure_categories"}
    allowed_modes = {"patch", "analysis", "review", "review_and_patch", "diagnosis"}
    allowed_failures = {"model_reasoning", "retrieval", "context_truncation", "execution",
                        "validation", "security_concurrency", "api_contract", "provider_protocol"}
    for task in tasks:
        if set(task) != required_task_keys:
            raise BenchmarkError(f"{task.get('id')}: task fields must be exactly the documented set")
        for field in ("id", "area", "prompt"):
            value = task[field]
            if not isinstance(value, str) or not value.strip() or len(value) > 8_000:
                raise BenchmarkError(f"{task['id']}: {field} must be non-empty text within 8000 characters")
        if not isinstance(task["mode"], str) or task["mode"] not in allowed_modes:
            raise BenchmarkError(f"{task['id']}: unsupported task mode")
        acceptance = task["acceptance"]
        if (not isinstance(acceptance, list) or not acceptance or len(acceptance) > 32
                or any(not isinstance(item, str) or not item.strip() or len(item) > 1_000
                       for item in acceptance)):
            raise BenchmarkError(f"{task['id']}: acceptance must contain 1-32 bounded non-empty strings")
        failures = task["failure_categories"]
        if (not isinstance(failures, list) or not failures or len(failures) > 16
                or any(not isinstance(item, str) or item not in allowed_failures for item in failures)
                or len(set(failures)) != len(failures)):
            raise BenchmarkError(f"{task['id']}: failure_categories contains invalid or duplicate values")
    policy = data.get("execution_policy")
    if not isinstance(policy, dict):
        raise BenchmarkError("execution_policy must be an object")
    if policy.get("network_during_task") is not False:
        raise BenchmarkError("network_during_task must be false")
    if policy.get("allow_commit_or_push") is not False:
        raise BenchmarkError("allow_commit_or_push must be false")
    weights = policy.get("score_weights")
    if not isinstance(weights, dict) or set(weights) != REQUIRED_WEIGHTS:
        raise BenchmarkError("score_weights must contain exactly the six documented weights")
    if any(type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)) or value < 0 for value in weights.values()):
        raise BenchmarkError("score_weights must contain finite nonnegative numbers")
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise BenchmarkError("score_weights must sum to 1.0")
    return data


def git(repo: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args], check=True, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise BenchmarkError(f"Git operation failed: {exc}") from exc
    return result.stdout.strip()


def prepare(manifest: dict[str, Any], repo: Path, workspace: Path, task_id: str) -> dict[str, str]:
    task_ids = {task["id"] for task in manifest["tasks"]}
    if task_id not in task_ids:
        raise BenchmarkError(f"Unknown task_id: {task_id}")
    repo = repo.resolve(strict=True)
    workspace = workspace.expanduser().resolve()
    if workspace.exists():
        raise BenchmarkError(f"Workspace already exists; refusing to overwrite: {workspace}")
    if workspace == repo or repo in workspace.parents or workspace in repo.parents:
        raise BenchmarkError("Workspace must be outside the source checkout and not contain it")
    expected = manifest["source"]["commit"]
    actual = git(repo, "rev-parse", "HEAD")
    if actual != expected:
        raise BenchmarkError(f"Source checkout mismatch: expected {expected}, found {actual}")
    workspace.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "worktree", "add", "--detach", str(workspace), expected)
    checked_out = git(workspace, "rev-parse", "HEAD")
    if checked_out != expected:
        raise BenchmarkError(f"Prepared worktree mismatch: expected {expected}, found {checked_out}")
    return {
        "task_id": task_id,
        "source_commit": expected,
        "workspace": str(workspace),
        **execution_safety_metadata(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path,
                        default=Path(__file__).with_name("v1") / "tasks.json")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="validate the fixed task manifest")
    prep = sub.add_parser("prepare", help="create a detached worktree from a local pinned checkout")
    prep.add_argument("--repo", type=Path, required=True)
    prep.add_argument("--workspace", type=Path, required=True)
    prep.add_argument("--task-id", required=True, choices=EXPECTED_IDS)
    args = parser.parse_args()
    try:
        manifest = load_manifest(args.manifest)
        if args.command == "validate":
            print(json.dumps({"status": "valid_specification", "benchmark_id": manifest["benchmark_id"],
                              "tasks": len(manifest["tasks"]), "source_commit": manifest["source"]["commit"]}))
        else:
            print(json.dumps(prepare(manifest, args.repo, args.workspace, args.task_id)))
        return 0
    except BenchmarkError as exc:
        print(f"benchmark setup error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from scripts.verify_kernel_baseline import BaselineMismatch, verify_baseline


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks/linux-kernel/tasks.v0.1.json"


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def make_repo(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "kernel"
    root.mkdir()
    git_init = subprocess.run(["git", "init", str(root)], check=True, capture_output=True, text=True)
    del git_init
    git(root, "config", "user.email", "benchmark@example.invalid")
    git(root, "config", "user.name", "Benchmark Fixture")
    (root / "README").write_text("fixture\n", encoding="utf-8")
    git(root, "add", "README")
    git(root, "commit", "-m", "baseline")
    return root, git(root, "rev-parse", "HEAD")


def manifest_for(tmp_path: Path, commit: str) -> Path:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["source"]["commit"] = commit
    target = tmp_path / "manifest.json"
    target.write_text(json.dumps(data), encoding="utf-8")
    return target


def test_verifies_exact_clean_commit_without_network(tmp_path: Path) -> None:
    root, commit = make_repo(tmp_path)
    result = verify_baseline(root, manifest_for(tmp_path, commit))
    assert result == {
        "verified": True,
        "repository": str(root.resolve()),
        "tag": "v6.12.121",
        "commit": commit,
        "clean": True,
        "network_used": False,
    }


def test_rejects_wrong_commit(tmp_path: Path) -> None:
    root, _ = make_repo(tmp_path)
    with pytest.raises(BaselineMismatch, match="HEAD mismatch"):
        verify_baseline(root, manifest_for(tmp_path, "0" * 40))


def test_rejects_dirty_checkout_and_untracked_files(tmp_path: Path) -> None:
    root, commit = make_repo(tmp_path)
    (root / "untracked").write_text("not clean", encoding="utf-8")
    with pytest.raises(BaselineMismatch, match="not clean"):
        verify_baseline(root, manifest_for(tmp_path, commit))


def test_rejects_non_repository(tmp_path: Path) -> None:
    root = tmp_path / "not-git"
    root.mkdir()
    with pytest.raises(BaselineMismatch, match="Unable to inspect"):
        verify_baseline(root, manifest_for(tmp_path, "0" * 40))

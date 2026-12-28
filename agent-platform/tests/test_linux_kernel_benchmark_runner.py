import json
import subprocess
import sys
from pathlib import Path

RUNNER = Path(__file__).parents[1] / "benchmarks" / "linux-kernel-driver" / "runner.py"
MANIFEST = RUNNER.with_name("v1") / "tasks.json"


def invoke(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(RUNNER), "--manifest", str(MANIFEST), *args],
                          text=True, capture_output=True, timeout=15)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, text=True,
                          capture_output=True).stdout.strip()


def test_manifest_is_valid_and_explicitly_not_a_score():
    result = invoke("validate")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["status"] == "valid_specification"
    assert data["tasks"] == 10


def test_prepare_requires_exact_pinned_commit_and_creates_detached_worktree(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Benchmark Test")
    (repo / "README").write_text("fixture\n")
    git(repo, "add", "README")
    git(repo, "commit", "-m", "fixture")
    workspace = tmp_path / "worktrees" / "task-01"

    result = invoke("prepare", "--repo", str(repo), "--workspace", str(workspace), "--task-id", "LKD-01")
    assert result.returncode == 2
    assert "Source checkout mismatch" in result.stderr
    assert not workspace.exists()


def test_prepare_refuses_existing_workspace(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Benchmark Test")
    (repo / "README").write_text("fixture\n")
    git(repo, "add", "README")
    git(repo, "commit", "-m", "fixture")
    workspace = tmp_path / "already-there"
    workspace.mkdir()
    result = invoke("prepare", "--repo", str(repo), "--workspace", str(workspace), "--task-id", "LKD-01")
    assert result.returncode == 2
    assert "already exists" in result.stderr

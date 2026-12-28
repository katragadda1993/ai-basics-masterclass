import importlib.util
import json
import subprocess
import sys
from pathlib import Path

RUNNER = Path(__file__).parents[1] / "benchmarks" / "linux-kernel-driver" / "runner.py"
MANIFEST = RUNNER.with_name("v1") / "tasks.json"

SPEC = importlib.util.spec_from_file_location("linux_kernel_benchmark_runner", RUNNER)
assert SPEC is not None and SPEC.loader is not None
RUNNER_MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER_MODULE)


def invoke(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(RUNNER), "--manifest", str(MANIFEST), *args],
                          text=True, capture_output=True, timeout=15)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, text=True,
                          capture_output=True).stdout.strip()


def test_runner_does_not_claim_to_enforce_network_isolation():
    assert RUNNER_MODULE.execution_safety_metadata() == {
        "network": "not_enforced_by_runner",
        "external_writes": "not_permitted",
    }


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


def test_manifest_rejects_policy_with_wrong_type(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["execution_policy"] = []
    manifest = tmp_path / "malformed.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "execution_policy must be an object" in result.stderr
    assert "Traceback" not in result.stderr


def test_manifest_rejects_boolean_score_weight(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["execution_policy"]["score_weights"]["functional_correctness"] = True
    manifest = tmp_path / "boolean-weight.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "finite nonnegative numbers" in result.stderr


def test_manifest_cannot_silently_advance_pinned_kernel_commit(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["source"]["commit"] = "a" * 40
    manifest = tmp_path / "different-source.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "immutable pinned commit" in result.stderr


def test_manifest_rejects_non_finite_score_weight(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["execution_policy"]["score_weights"]["functional_correctness"] = float("inf")
    manifest = tmp_path / "infinite-weight.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "finite nonnegative numbers" in result.stderr
    assert "Traceback" not in result.stderr


def test_manifest_rejects_task_with_extra_untrusted_fields(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["tasks"][0]["command"] = "arbitrary shell command"
    manifest = tmp_path / "extra-task-field.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "task fields must be exactly" in result.stderr
    assert "Traceback" not in result.stderr


def test_manifest_rejects_empty_acceptance_oracle(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["tasks"][0]["acceptance"] = []
    manifest = tmp_path / "empty-oracle.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "acceptance must contain" in result.stderr


def test_manifest_rejects_unknown_failure_category(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["tasks"][0]["failure_categories"].append("arbitrary_category")
    manifest = tmp_path / "unknown-category.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "failure_categories contains invalid" in result.stderr


def test_manifest_rejects_unbounded_task_prompt(tmp_path: Path):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["tasks"][0]["prompt"] = "x" * 8_001
    manifest = tmp_path / "oversized-prompt.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = invoke("--manifest", str(manifest), "validate")
    assert result.returncode == 2
    assert "prompt must be non-empty text" in result.stderr
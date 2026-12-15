"""Verify a local benchmark source checkout without network access."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any


class BaselineMismatch(RuntimeError):
    """Raised when a checkout cannot be proven to match the pinned baseline."""


def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise BaselineMismatch("Unable to inspect the local Git checkout.") from exc
    return result.stdout.strip()


def verify_baseline(repository: Path, manifest_path: Path) -> dict[str, Any]:
    """Return verified provenance; never fetch or mutate the supplied checkout."""
    root = repository.resolve(strict=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source = manifest["source"]
    expected = source["commit"]
    if not isinstance(expected, str) or len(expected) != 40:
        raise BaselineMismatch("Manifest commit must be a full 40-character object ID.")

    actual = _git(root, "rev-parse", "HEAD")
    if actual != expected:
        raise BaselineMismatch(f"HEAD mismatch: expected {expected}, found {actual}.")

    inside = _git(root, "rev-parse", "--show-toplevel")
    if Path(inside).resolve(strict=True) != root:
        raise BaselineMismatch("Git resolved a different repository root.")

    dirty = _git(root, "status", "--porcelain", "--untracked-files=all")
    if dirty:
        raise BaselineMismatch("Baseline checkout is not clean; use a fresh disposable worktree.")

    return {
        "verified": True,
        "repository": str(root),
        "tag": source["tag"],
        "commit": actual,
        "clean": True,
        "network_used": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Existing local Linux source checkout")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "benchmarks/linux-kernel/tasks.v0.1.json",
    )
    args = parser.parse_args()
    try:
        print(json.dumps(verify_baseline(args.repository, args.manifest), indent=2))
    except (BaselineMismatch, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(2, f"baseline verification failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

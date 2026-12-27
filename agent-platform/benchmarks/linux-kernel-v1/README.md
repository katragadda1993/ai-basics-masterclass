# Deprecated benchmark alias

Status: **deprecated; do not execute this manifest**.

The canonical Linux kernel and driver benchmark is now:

- Directory: [`../linux-kernel-driver-v1/`](../linux-kernel-driver-v1/)
- Manifest: [`../linux-kernel-driver-v1/tasks.json`](../linux-kernel-driver-v1/tasks.json)
- Task set: LKD-01 through LKD-10
- Pinned source: Linux stable `v6.18.68`, commit `a3c82e3f4eda6662daba4bc5b67b4078cc76aa60`.

This directory is retained for compatibility with existing links. Its former task list used a different source commit and scoring rubric under the same benchmark version label, which could make results incomparable. Use only the canonical driver benchmark for new runs. Do not silently merge old scores into canonical results.

A future benchmark refresh must use a new versioned directory and immutable source commit.

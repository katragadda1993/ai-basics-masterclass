# Session 71 — Canonicalize Linux benchmark manifests

Date: 2026-12-27

## Inspected first
- Read Session 70, the current provider capability/contract implementation and tests, MCP settings tests, and both Linux benchmark manifests.
- Confirmed the provider contract suite already covers Chat Completions and Responses API parsing, fragmented streams, multiple tool calls, malformed/truncated arguments, finish reasons, and call-ID association. No duplicate provider parser was added.
- Found two benchmark directories both labeled v1 with overlapping LKD-01..LKD-10 tasks but different pinned Linux commits and scoring rubrics.

## Shipped
- Marked `benchmarks/linux-kernel-v1/` as a deprecated compatibility alias.
- Replaced its old machine-readable task manifest with a pointer to the canonical `benchmarks/linux-kernel-driver-v1/tasks.json`.
- Kept the original canonical driver benchmark manifest immutable (Linux v6.18.68, commit `a3c82e3f4eda6662daba4bc5b67b4078cc76aa60`).
- Did not delete historical paths or merge results, avoiding broken links and incomparable benchmark scores.

## Why this matters
The two v1 manifests had overlapping task IDs but different source snapshots and rubrics. A harness could accidentally report results from the older manifest as if they were the canonical driver benchmark. The alias now explicitly says `do_not_execute` and points to the one supported manifest.

## Alternatives considered
1. Delete the older directory: rejected because existing links and references may depend on it.
2. Keep both active and rely on directory naming: rejected because both were labeled v1 and reused task IDs.
3. Retain the old path as a deprecated alias and point it to one canonical manifest: selected; backward-compatible and removes ambiguity.

## Current public compatibility check
- Official MCP Python SDK docs now describe v2 as the current stable line; PyPI/GitHub release metadata identifies v2.4.1, released 2026-12-21. SDK v1 is maintenance-only and Python 3.11+ is required.
- The repository still pins `mcp==1.30.1`. It was not upgraded: current code uses v1 adapter imports, and a dependency bump without an adapter migration/contract run risks breaking stdio and Streamable HTTP.
- Linux stable v6.18.71 was released 2026-12-23 (commit `68322516d3972657bbf338e17fd1dcad276aa2ad`). The benchmark v1 pin remains unchanged to preserve reproducibility; a source refresh requires a new benchmark version.

Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/
- https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux/%2B/refs/heads/linux-6.18.y

## Verification actually performed
- GitHub connector updated both deprecated alias files successfully.
- Commit SHAs returned:
  - README: `ae65305af5042d0d8b1b6b21e3d465d8b2e825cf`
  - manifest: `6e2489569567da142f7804c2cd979cbc3565e6b5`
- No local checkout was available; pytest, Ruff, mypy, JSON schema validation, and benchmark execution were not run.
- No model or kernel benchmark result is claimed.

## Remaining risks
- No automated benchmark runner check yet asserts that deprecated manifests are skipped.
- Canonical task fixture/gold-answer implementation and actual benchmark baseline remain incomplete.
- MCP SDK v2 migration and real local mock-server lifecycle acceptance tests remain outstanding.
- No GitHub MCP server credentials were configured or used.

## Next milestone
Add a manifest validator that rejects duplicate active benchmark IDs and skips deprecated aliases, then execute it against both benchmark directories. Continue the MCP lifecycle/security acceptance suite and isolate a v2 adapter before any SDK dependency change.

The product remains an early engineering core, not a complete installable application. Preserve the `agent-platform/` boundary, curriculum, no-hosted-CI policy, and enabled schedules.

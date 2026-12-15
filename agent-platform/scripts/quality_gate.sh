#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
required=(python pytest ruff mypy)
missing=()
for tool in "${required[@]}"; do command -v "$tool" >/dev/null 2>&1 || missing+=("$tool"); done
if (("${#missing[@]}" > 0)); then printf 'ERROR: missing required tools: %s\n' "${missing[*]}" >&2; printf 'Install with: python -m pip install -e ".[dev]"\n' >&2; exit 2; fi
run() { printf '\n==> %s\n' "$*"; "$@"; }
run python -m pip check
run ruff format --check src tests scripts
run ruff check src tests scripts
run mypy src
run pytest -q
security_missing=()
if command -v pip-audit >/dev/null 2>&1; then run pip-audit; else security_missing+=(pip-audit); fi
if command -v bandit >/dev/null 2>&1; then run bandit -q -r src; else security_missing+=(bandit); fi
if (("${#security_missing[@]}" > 0)); then printf '\nINCOMPLETE: optional security scans not run (missing: %s).\n' "${security_missing[*]}"; printf 'Install scanners separately: python -m pip install pip-audit bandit\n'; exit 3; fi
printf '\nQUALITY GATE PASSED: static checks, tests, dependency consistency and security scans completed.\n'

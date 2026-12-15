# Repeatable local quality gate

Run from the product folder:

```bash
python -m pip install -e '.[dev]'
python -m pip install pip-audit bandit
bash scripts/quality_gate.sh
```

The script fails closed when required developer tools are missing. It runs dependency consistency, format verification, lint, strict mypy, the full pytest suite, dependency vulnerability audit (pip-audit) and source security lint (Bandit). Missing optional security scanners produce exit code 3 and an explicit INCOMPLETE result; that is not a pass. Any failed command stops immediately with its original non-zero status.

This is a local developer gate, not a claim that every supply-chain/release gate is covered. It does not replace clean-install/upgrade tests, SBOM/license review, secret scanning, container hardening, protocol interoperability testing, or release sign-off. No hosted CI is configured by this script.

For a quick health/API check during development:

```bash
pytest -q tests/test_health.py
uvicorn agent_platform.api.app:app --host 127.0.0.1 --port 8000
curl --fail http://127.0.0.1:8000/health
```

Do not describe the product as production-ready unless the documented release gates and deployment-specific tests have also passed.

"""Session 027: narrow, evidence-aware verifier teaching lab.

Python 3.10+, standard library only. This is deliberately NOT a general math parser.
"""
from dataclasses import dataclass
from typing import Literal
import re

Status = Literal["pass", "fail", "unknown"]

@dataclass(frozen=True)
class CheckResult:
    status: Status
    rule_id: str
    evidence_refs: tuple[str, ...]
    checker_version: str
    explanation: str

VERSION = "arith-checker-1.0"

def check_integer_equation(claim: str, evidence_ref: str | None) -> CheckResult:
    """Check only statements of the form '2*x+3=11' with integer arithmetic."""
    if not evidence_ref:
        return CheckResult("unknown", "ARITH-001", (), VERSION,
                           "No provenance reference supplied.")
    s = claim.replace(" ", "")
    match = re.fullmatch(r"(-?\d+)\*x([+-]\d+)?=(-?\d+)", s)
    if not match:
        return CheckResult("unknown", "ARITH-001", (evidence_ref,), VERSION,
                           "Outside the deliberately restricted grammar.")
    a, b, c = int(match.group(1)), int(match.group(2) or 0), int(match.group(3))
    if a == 0:
        return CheckResult("fail", "ARITH-001", (evidence_ref,), VERSION,
                           "Zero coefficient is not accepted by this rule.")
    ok = (a * 4 + b == c)  # lab's declared fixture: x=4
    return CheckResult("pass" if ok else "fail", "ARITH-001",
                       (evidence_ref,), VERSION,
                       "Equation holds for fixture x=4." if ok else
                       "Equation contradicts fixture x=4.")

def first_failure(results: list[CheckResult]) -> int | None:
    for i, result in enumerate(results, start=1):
        if result.status == "fail":
            return i
    return None

def main():
    trace = [
        ("2*x+3=11", "trace://math-fixture/step-1"),
        ("2*x=8", "trace://math-fixture/step-2"),
        ("2*x=14", "trace://math-fixture/step-3"),
        ("x=4", None),
    ]
    results = [check_integer_equation(claim, ref) for claim, ref in trace]
    assert [r.status for r in results] == ["pass", "pass", "fail", "unknown"]
    assert first_failure(results) == 3

    # Correct-looking final answer cannot erase an earlier invalid step.
    outcome_correct = True
    process_valid = all(r.status == "pass" for r in results)
    assert outcome_correct is True
    assert process_valid is False

    # Unsupported claim / absent provenance must remain unknown, not pass.
    missing = check_integer_equation("2*x+3=11", None)
    assert missing.status == "unknown"

    # Out-of-grammar content is not executed or guessed.
    hostile = check_integer_equation("__import__('os').system('echo unsafe')", "trace://x")
    assert hostile.status == "unknown"

    print("Session 027 verifier lab")
    print("Step verdicts:", [r.status for r in results])
    print("First failure:", first_failure(results))
    print("Outcome correct:", outcome_correct)
    print("Process valid:", process_valid)
    print("Missing evidence:", missing.status)
    print("Unsupported grammar:", hostile.status)
    print("All assertions passed.")

if __name__ == "__main__":
    main()

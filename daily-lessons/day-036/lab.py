"""Session 036: framework-neutral orchestration reference lab.
Run: python lab.py | Python 3.10+, standard library only.
No external tools or device access.
"""
from dataclasses import dataclass, field
from typing import Protocol

@dataclass(frozen=True)
class Task:
    run_id: str
    domain: str
    question: str
    device_revision: str
    requested_action: str = "read"

@dataclass(frozen=True)
class Evidence:
    ref: str
    revision: str
    claim: str

@dataclass(frozen=True)
class Proposal:
    specialist: str
    conclusion: str
    evidence_refs: tuple[str, ...]
    action: str = "none"

@dataclass(frozen=True)
class Verdict:
    status: str
    reason: str

class ToolPort(Protocol):
    def read_snapshot(self, revision: str) -> Evidence: ...

class Specialist(Protocol):
    def run(self, task: Task, tools: ToolPort) -> Proposal: ...

class FakeTools:
    def __init__(self, revision="R2", evidence=True):
        self.revision, self.evidence = revision, evidence
        self.calls = 0
    def read_snapshot(self, revision: str) -> Evidence:
        self.calls += 1
        if not self.evidence:
            raise RuntimeError("evidence unavailable")
        return Evidence("capture-001", self.revision,
                        "CLOCK_VALID=0; PORT_READY=0")

class SoundWireSpecialist:
    def run(self, task: Task, tools: ToolPort) -> Proposal:
        item = tools.read_snapshot(task.device_revision)
        return Proposal("soundwire", "Clock-valid is low in the supplied capture.",
                        (item.ref,), task.requested_action)

class Router:
    def route(self, task: Task) -> str:
        if task.domain in {"soundwire", "hda"}:
            return task.domain
        raise ValueError("unsupported domain")

class Verifier:
    def verify(self, task: Task, proposal: Proposal,
               evidence: list[Evidence]) -> Verdict:
        if not evidence:
            return Verdict("unknown", "No evidence supplied")
        if any(e.revision != task.device_revision for e in evidence):
            return Verdict("fail", "Device revision mismatch")
        refs = {e.ref for e in evidence}
        if not set(proposal.evidence_refs).issubset(refs):
            return Verdict("fail", "Proposal cites missing evidence")
        if proposal.action not in {"read", "none"}:
            return Verdict("approval_required", "High-impact action needs approval")
        return Verdict("pass", "Evidence and action contract validated")

@dataclass
class RunState:
    task: Task
    status: str = "created"
    selected: str = ""
    proposal: Proposal | None = None
    verdict: Verdict | None = None
    events: list[str] = field(default_factory=list)

class FrameworkAdapter(Protocol):
    def invoke(self, task: Task, specialist: Specialist,
               tools: ToolPort) -> Proposal: ...

class DirectAdapter:
    """Real adapters translate framework-native state/messages to domain ports."""
    def invoke(self, task, specialist, tools):
        return specialist.run(task, tools)

def execute(task, tools, adapter, specialist, approval=False):
    state = RunState(task)
    state.events.append("intake_validated")
    state.selected = Router().route(task)
    state.events.append("routed:" + state.selected)
    try:
        state.proposal = adapter.invoke(task, specialist, tools)
        state.events.append("proposal_created")
        # A real adapter returns evidence and proposal together.
        evidence = [tools.read_snapshot(task.device_revision)]
        state.verdict = Verifier().verify(task, state.proposal, evidence)
    except RuntimeError as exc:
        state.verdict = Verdict("unknown", str(exc))
    if state.verdict.status == "approval_required" and approval:
        state.verdict = Verdict("pass", "Approval fixture accepted; production binds exact payload")
    state.status = state.verdict.status
    state.events.append("verified:" + state.status)
    return state

def tests():
    adapter, specialist = DirectAdapter(), SoundWireSpecialist()
    task = Task("run-1", "soundwire", "Investigate readiness", "R2")
    state = execute(task, FakeTools(), adapter, specialist)
    assert state.status == "pass" and state.selected == "soundwire"

    try:
        Router().route(Task("x", "unknown", "q", "R2"))
        raise AssertionError("unknown route should fail")
    except ValueError:
        pass

    missing = execute(task, FakeTools(evidence=False), adapter, specialist)
    assert missing.status == "unknown"

    mismatch = execute(Task("run-2", "soundwire", "Investigate", "R1"),
                       FakeTools(revision="R2"), adapter, specialist)
    assert mismatch.status == "fail"

    high = execute(Task("run-3", "soundwire", "Reset device", "R2", "reset"),
                   FakeTools(), adapter, specialist, approval=False)
    assert high.status == "approval_required"
    assert state.events[0] == "intake_validated"
    print("PASS: routing, evidence, revision, unknown and approval gates")

if __name__ == "__main__":
    tests()

#!/usr/bin/env python3
"""Session 031: educational durable workflow / idempotency simulator."""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json

class State(str, Enum):
    CREATED="CREATED"; VALIDATED="VALIDATED"; AWAITING_APPROVAL="AWAITING_APPROVAL"
    EXECUTING="EXECUTING"; VERIFYING="VERIFYING"; COMPLETED="COMPLETED"; CANCELLED="CANCELLED"

@dataclass
class Event:
    event_id: str
    kind: str
    payload: dict

@dataclass
class Receiver:
    receipts: dict = field(default_factory=dict)
    effects: int = 0
    def submit(self, key: str, payload: dict) -> str:
        if key in self.receipts:
            return self.receipts[key]
        # Simulated atomic receiver-side effect and receipt.
        self.effects += 1
        result = f"accepted-{self.effects}"
        self.receipts[key] = result
        return result

@dataclass
class Workflow:
    workflow_id: str
    state: State = State.CREATED
    version: int = 0
    events: list = field(default_factory=list)
    consumed: set = field(default_factory=set)
    approval_hash: str | None = None
    result: str | None = None

    def transition(self, expected: State, new: State, kind: str, payload=None):
        if self.state != expected:
            raise ValueError(f"illegal/stale transition: {self.state} != {expected}")
        self.version += 1
        self.state = new
        self.events.append(Event(f"{self.workflow_id}:{self.version}", kind, payload or {}))

    def consume_once(self, event: Event) -> bool:
        if event.event_id in self.consumed:
            return False
        self.consumed.add(event.event_id)
        self.events.append(event)
        return True

def digest(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()

def demo():
    wf = Workflow("wf-031")
    wf.transition(State.CREATED, State.VALIDATED, "Validated")
    action = {"device_revision": "R2", "test_plan": "clock-observation"}
    wf.approval_hash = digest(action)
    wf.transition(State.VALIDATED, State.AWAITING_APPROVAL, "ApprovalRequested",
                  {"payload_hash": wf.approval_hash})

    changed = {**action, "test_plan": "reset-device"}
    assert digest(changed) != wf.approval_hash  # old approval cannot authorize changed payload
    assert wf.approval_hash == digest(action)

    wf.transition(State.AWAITING_APPROVAL, State.EXECUTING, "Approved",
                  {"payload_hash": wf.approval_hash})
    receiver = Receiver()
    key = f"{wf.workflow_id}:submit-test:v1"

    # Remote action succeeds; caller loses response and retries.
    first = receiver.submit(key, action)
    retry = receiver.submit(key, action)
    assert first == retry and receiver.effects == 1

    wf.result = retry
    wf.transition(State.EXECUTING, State.VERIFYING, "ResultReceived")
    wf.transition(State.VERIFYING, State.COMPLETED, "Verified")

    duplicate = Event("broker-event-77", "TestCompleted", {"result": retry})
    assert wf.consume_once(duplicate) is True
    assert wf.consume_once(duplicate) is False

    # Replaying recorded transition kinds preserves the terminal state.
    transition_kinds = [e.kind for e in wf.events if e.event_id.startswith(wf.workflow_id + ":")]
    assert transition_kinds == ["Validated", "ApprovalRequested", "Approved",
                                "ResultReceived", "Verified"]
    assert wf.state == State.COMPLETED

    try:
        wf.transition(State.EXECUTING, State.COMPLETED, "Illegal")
        raise AssertionError("illegal transition was accepted")
    except ValueError:
        pass

    print("Session 031 durable workflow simulator")
    print(f"workflow={wf.workflow_id} state={wf.state.value} version={wf.version}")
    print(f"receiver_effects={receiver.effects} idempotent_retry={first == retry}")
    print("duplicate_event_ignored=True changed_payload_invalidates_approval=True")
    print("ALL ASSERTIONS PASSED")

if __name__ == "__main__":
    demo()

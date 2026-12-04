"""Session 035 deterministic resilience simulator; Python 3.10+."""
from dataclasses import dataclass
from enum import Enum
import random
import threading
import time

class Failure(Exception):
    def __init__(self, kind, transient=True):
        super().__init__(kind)
        self.kind, self.transient = kind, transient

class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

@dataclass
class RetryBudget:
    remaining: int
    def take(self):
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        return True

class CircuitBreaker:
    def __init__(self, threshold=2, cooldown=5.0, clock=None):
        self.threshold, self.cooldown = threshold, cooldown
        self.clock = clock or time.monotonic
        self.state = CircuitState.CLOSED
        self.failures, self.opened_at = 0, None
        self.probe_in_flight = False

    def before_call(self):
        if self.state == CircuitState.OPEN:
            if self.clock() - self.opened_at < self.cooldown:
                raise Failure("circuit_open", transient=False)
            self.state = CircuitState.HALF_OPEN
        if self.state == CircuitState.HALF_OPEN:
            if self.probe_in_flight:
                raise Failure("probe_busy", transient=False)
            self.probe_in_flight = True

    def success(self):
        self.failures = 0
        self.state = CircuitState.CLOSED
        self.probe_in_flight = False
        self.opened_at = None

    def failure(self):
        self.probe_in_flight = False
        self.failures += 1
        if self.state == CircuitState.HALF_OPEN or self.failures >= self.threshold:
            self.state = CircuitState.OPEN
            self.opened_at = self.clock()

class Bulkhead:
    def __init__(self, capacity):
        self.sem = threading.BoundedSemaphore(capacity)
    def acquire(self):
        if not self.sem.acquire(blocking=False):
            raise Failure("bulkhead_full", transient=True)
    def release(self):
        self.sem.release()

def retry_delay(attempt, base=0.25, cap=4.0, rng=None):
    rng = rng or random.Random()
    return rng.uniform(0.0, min(cap, base * (2 ** attempt)))

def call_with_resilience(operation, *, deadline, budget, breaker,
                         bulkhead, max_retries=2, clock=None,
                         sleeper=None, rng=None):
    clock = clock or time.monotonic
    sleeper = sleeper or time.sleep
    rng = rng or random.Random(7)
    attempt = 0
    while True:
        if deadline - clock() <= 0:
            raise Failure("deadline_exceeded", transient=False)
        breaker.before_call()
        bulkhead.acquire()
        try:
            result = operation()
            breaker.success()
            return result
        except Failure as exc:
            breaker.failure()
            if not exc.transient or attempt >= max_retries or not budget.take():
                raise
            delay = retry_delay(attempt, rng=rng)
            if clock() + delay >= deadline:
                raise Failure("deadline_would_expire", transient=False)
            attempt += 1
            sleeper(delay)
        finally:
            bulkhead.release()

def main():
    rng = random.Random(11)
    delays = [retry_delay(i, rng=rng) for i in range(4)]
    assert all(0 <= d <= min(4.0, 0.25 * 2**i) for i, d in enumerate(delays))

    budget = RetryBudget(1)
    assert budget.take() and not budget.take()

    now = [0.0]
    clock = lambda: now[0]
    breaker = CircuitBreaker(threshold=2, cooldown=3, clock=clock)
    breaker.failure()
    breaker.failure()
    assert breaker.state == CircuitState.OPEN
    try:
        breaker.before_call()
        raise AssertionError("open breaker admitted call")
    except Failure as e:
        assert e.kind == "circuit_open"
    now[0] = 4.0
    breaker.before_call()
    assert breaker.state == CircuitState.HALF_OPEN
    breaker.success()
    assert breaker.state == CircuitState.CLOSED

    class FakeTime:
        value = 0.0
        def now(self): return self.value
        def sleep(self, n): self.value += n
    ft = FakeTime()
    attempts = [0]
    def flaky():
        attempts[0] += 1
        if attempts[0] == 1:
            raise Failure("temporary", transient=True)
        return "ok"
    result = call_with_resilience(
        flaky, deadline=10, budget=RetryBudget(2),
        breaker=CircuitBreaker(clock=ft.now), bulkhead=Bulkhead(1),
        clock=ft.now, sleeper=ft.sleep, rng=random.Random(1))
    assert result == "ok" and attempts[0] == 2

    calls = [0]
    def permanent():
        calls[0] += 1
        raise Failure("bad_request", transient=False)
    try:
        call_with_resilience(
            permanent, deadline=10, budget=RetryBudget(5),
            breaker=CircuitBreaker(), bulkhead=Bulkhead(1),
            clock=lambda: 0.0, sleeper=lambda _: None)
        raise AssertionError("expected permanent failure")
    except Failure as e:
        assert e.kind == "bad_request" and calls[0] == 1

    try:
        call_with_resilience(
            lambda: "never", deadline=0, budget=RetryBudget(1),
            breaker=CircuitBreaker(), bulkhead=Bulkhead(1),
            clock=lambda: 1.0)
        raise AssertionError("expected deadline failure")
    except Failure as e:
        assert e.kind == "deadline_exceeded"

    print("Session 035 resilience lab: all assertions passed")
    print("Backoff samples:", [round(x, 3) for x in delays])
    print("Circuit breaker: closed -> open -> half_open -> closed")

if __name__ == "__main__":
    main()

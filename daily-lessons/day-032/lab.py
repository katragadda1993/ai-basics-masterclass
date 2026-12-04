"""Session 032: educational tenant-scoped memory/context retrieval lab."""
from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
import math
import re

class Kind(str, Enum):
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"

@dataclass(frozen=True)
class Memory:
    memory_id: str
    tenant_id: str
    kind: Kind
    content: str
    source_ref: str
    created_at: datetime
    expires_at: datetime | None
    confidence: float
    status: str = "active"
    version: int = 1

def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))

def score(m: Memory, query: str, now: datetime) -> float:
    q, body = tokens(query), tokens(m.content)
    relevance = len(q & body) / max(1, len(q))
    age_days = max(0.0, (now - m.created_at).total_seconds() / 86400)
    recency = math.exp(-age_days / 30.0)
    return 0.65 * relevance + 0.20 * recency + 0.15 * m.confidence

def retrieve(records: list[Memory], tenant: str, query: str,
             now: datetime, token_budget: int) -> list[Memory]:
    # Authorization and lifecycle filters happen BEFORE ranking.
    eligible = [m for m in records
                if m.tenant_id == tenant and m.status == "active"
                and (m.expires_at is None or m.expires_at > now)
                and len(tokens(query) & tokens(m.content)) > 0]
    ranked = sorted(eligible, key=lambda m: score(m, query, now), reverse=True)
    selected, used = [], 0
    for m in ranked:
        cost = len(m.content.split())  # rough word proxy, not a tokenizer
        if used + cost <= token_budget:
            selected.append(m)
            used += cost
    return selected

def supersede(records: list[Memory], memory_id: str, replacement: Memory) -> list[Memory]:
    out = [replace(m, status="superseded") if m.memory_id == memory_id else m
           for m in records]
    out.append(replacement)
    return out

def main() -> None:
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    records = [
        Memory("m1", "tenant-a", Kind.EPISODIC,
               "SoundWire capture cap77 clock valid low on revision R2",
               "cap77", now - timedelta(days=1), None, 0.98),
        Memory("m2", "tenant-a", Kind.SEMANTIC,
               "Revision R1 used an older port readiness sequence",
               "spec-r1", now - timedelta(days=400), now - timedelta(days=1), 0.8),
        Memory("m3", "tenant-b", Kind.EPISODIC,
               "SoundWire clock valid low on R2 private trace",
               "private-cap", now, None, 1.0),
        Memory("m4", "tenant-a", Kind.SEMANTIC,
               "Unverified speculation says codec permanently damaged",
               "chat-9", now, None, 0.2),
    ]
    found = retrieve(records, "tenant-a", "SoundWire clock valid R2",
                     now, token_budget=30)
    ids = {m.memory_id for m in found}
    assert "m1" in ids
    assert "m3" not in ids, "cross-tenant memory leaked"
    assert "m4" not in ids, "zero-relevance memory returned"
    assert "m2" not in ids, "expired memory returned"
    assert all(m.tenant_id == "tenant-a" for m in found)

    replacement = Memory("m5", "tenant-a", Kind.SEMANTIC,
                         "Verified R2 port readiness requires clock valid",
                         "spec-r2", now, None, 0.99)
    updated = supersede(records, "m4", replacement)
    assert next(m for m in updated if m.memory_id == "m4").status == "superseded"
    assert any(m.memory_id == "m5" for m in updated)

    tiny = retrieve(records, "tenant-a", "SoundWire clock valid R2",
                    now, token_budget=3)
    assert sum(len(m.content.split()) for m in tiny) <= 3

    print("Session 032 memory retrieval lab")
    print(f"Authorized active results: {sorted(ids)}")
    print("Cross-tenant isolation: PASS")
    print("Expiry filtering: PASS")
    print("Zero-relevance filtering: PASS")
    print("Supersession lineage: PASS")
    print("Token-budget bound (word proxy): PASS")
    print("All assertions passed.")

if __name__ == "__main__":
    main()

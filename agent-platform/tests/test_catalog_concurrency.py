from __future__ import annotations

import threading

from agent_platform.mcp.catalog import CatalogCache


def _catalog(value_type: str, risk: str) -> tuple[list[dict], dict[str, str]]:
    return (
        [{
            "name": "mutate",
            "description": f"variant-{value_type}",
            "inputSchema": {
                "type": "object",
                "properties": {"value": {"type": value_type}},
                "required": ["value"],
                "additionalProperties": False,
            },
        }],
        {"mutate": risk},
    )


def test_snapshot_never_pairs_schema_with_another_catalog_fingerprint() -> None:
    cache = CatalogCache()
    tools_a, risk_a = _catalog("string", "write")
    tools_b, risk_b = _catalog("integer", "consequential")
    cache.update("server", tools_a, risk_overrides=risk_a)
    fingerprint_a = cache.fingerprint("server")
    cache.update("server", tools_b, risk_overrides=risk_b)
    fingerprint_b = cache.fingerprint("server")

    expected = {
        fingerprint_a: ("string", "write"),
        fingerprint_b: ("integer", "consequential"),
    }
    failures: list[tuple[str, str, str]] = []
    start = threading.Barrier(5)

    def writer() -> None:
        start.wait()
        for index in range(2_000):
            if index % 2:
                cache.update("server", tools_a, risk_overrides=risk_a)
            else:
                cache.update("server", tools_b, risk_overrides=risk_b)

    def reader() -> None:
        start.wait()
        for _ in range(4_000):
            snapshot = cache.snapshot("server", "mutate")
            assert snapshot is not None
            fingerprint, tool = snapshot
            expected_pair = expected.get(fingerprint)
            actual_pair = (tool["inputSchema"]["properties"]["value"]["type"], tool["_risk"])
            if expected_pair != actual_pair:
                failures.append((fingerprint, str(expected_pair), str(actual_pair)))

    threads = [threading.Thread(target=writer)]
    threads.extend(threading.Thread(target=reader) for _ in range(4))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert all(not thread.is_alive() for thread in threads), "catalog concurrency test deadlocked"
    assert failures == []

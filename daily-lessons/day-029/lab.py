"""Educational LLM serving simulator: KV cache, batching, paging and speculation.

This is a deterministic systems model, not a GPU benchmark or production scheduler.
Python 3.10+, standard library only.
"""
from dataclasses import dataclass
from math import ceil
from statistics import median
from typing import Iterable


def kv_bytes(layers: int, batch: int, tokens: int, kv_heads: int,
             head_dim: int, bytes_per_element: int) -> int:
    values = (layers, batch, tokens, kv_heads, head_dim, bytes_per_element)
    if any(v <= 0 for v in values):
        raise ValueError("all dimensions must be positive")
    return 2 * layers * batch * tokens * kv_heads * head_dim * bytes_per_element


@dataclass
class Request:
    request_id: str
    arrival: int
    prompt_tokens: int
    output_tokens: int


def static_batch_completion(requests: list[Request], batch_size: int,
                            prefill_rate: float, decode_rate: float) -> dict[str, float]:
    """Toy waves: each batch waits for its slowest member before next wave."""
    if batch_size <= 0 or prefill_rate <= 0 or decode_rate <= 0:
        raise ValueError("batch size and rates must be positive")
    ordered = sorted(requests, key=lambda r: r.arrival)
    results = {}
    clock = 0.0
    for offset in range(0, len(ordered), batch_size):
        batch = ordered[offset:offset + batch_size]
        clock = max(clock, float(batch[0].arrival))
        prefill = max(r.prompt_tokens for r in batch) / prefill_rate
        decode = max(r.output_tokens for r in batch) / decode_rate
        clock += prefill + decode
        for r in batch:
            results[r.request_id] = clock
    return results


def continuous_admission_completion(requests: list[Request], capacity: int,
                                    prefill_rate: float, decode_rate: float) -> dict[str, float]:
    """Simplified event simulation; one token step per active sequence."""
    if capacity <= 0 or prefill_rate <= 0 or decode_rate <= 0:
        raise ValueError("capacity and rates must be positive")
    pending = sorted(requests, key=lambda r: r.arrival)
    active = []
    completed = {}
    now = 0.0
    while pending or active:
        while pending and pending[0].arrival <= now and len(active) < capacity:
            r = pending.pop(0)
            active.append({"r": r, "prefill_left": r.prompt_tokens / prefill_rate,
                           "generated": 0, "ready": False})
        if not active:
            now = float(pending[0].arrival)
            continue
        # Prefill is modeled as independent service work; decode shares one step interval.
        for item in active:
            if not item["ready"]:
                item["prefill_left"] -= 1.0
                if item["prefill_left"] <= 0:
                    item["ready"] = True
        ready = [x for x in active if x["ready"]]
        if ready:
            now += 1.0 / decode_rate
            for item in ready:
                item["generated"] += 1
        else:
            now += 1.0
        keep = []
        for item in active:
            if item["generated"] >= item["r"].output_tokens:
                completed[item["r"].request_id] = now
            else:
                keep.append(item)
        active = keep
    return completed


class PagedAllocator:
    def __init__(self, total_blocks: int, block_tokens: int):
        if total_blocks <= 0 or block_tokens <= 0:
            raise ValueError("allocator dimensions must be positive")
        self.total_blocks = total_blocks
        self.block_tokens = block_tokens
        self.free = set(range(total_blocks))
        self.owned: dict[str, list[int]] = {}

    def allocate_tokens(self, owner: str, tokens: int) -> int:
        if tokens < 0 or owner in self.owned:
            raise ValueError("invalid token count or duplicate owner")
        needed = ceil(tokens / self.block_tokens)
        if needed > len(self.free):
            raise MemoryError("insufficient KV blocks")
        chosen = sorted(self.free)[:needed]
        self.free.difference_update(chosen)
        self.owned[owner] = chosen
        return needed

    def release(self, owner: str) -> None:
        if owner not in self.owned:
            raise KeyError(owner)
        self.free.update(self.owned.pop(owner))

    def internal_waste_tokens(self, owner: str, tokens: int) -> int:
        blocks = len(self.owned[owner])
        return blocks * self.block_tokens - tokens


def speculative_acceptance(proposals: int, acceptance_probability: float,
                           trials: int, seed: int = 7) -> float:
    import random
    if proposals <= 0 or trials <= 0 or not 0 <= acceptance_probability <= 1:
        raise ValueError("invalid speculation parameters")
    rng = random.Random(seed)
    accepted = sum(rng.random() < acceptance_probability
                   for _ in range(proposals * trials))
    return accepted / (proposals * trials)


def percentile(values: Iterable[float], q: float) -> float:
    xs = sorted(values)
    if not xs or not 0 <= q <= 1:
        raise ValueError("values must be nonempty and q in [0,1]")
    return xs[round((len(xs) - 1) * q)]


def main():
    # KV cache: 32 layers, 8 sequences, 4096 tokens, 8 KV heads, dim 128, BF16.
    size = kv_bytes(32, 8, 4096, 8, 128, 2)
    print(f"KV cache estimate: {size / (1024 ** 3):.2f} GiB")
    assert size / (1024 ** 3) == 16.0

    reqs = [
        Request("r1", 0, 128, 16),
        Request("r2", 0, 512, 4),
        Request("r3", 1, 64, 24),
        Request("r4", 2, 256, 8),
        Request("r5", 3, 32, 12),
    ]
    static = static_batch_completion(reqs, 2, 128, 4)
    continuous = continuous_admission_completion(reqs, 2, 128, 4)
    print("Static completion:", static)
    print("Continuous completion:", continuous)
    assert set(static) == set(continuous) == {r.request_id for r in reqs}

    allocator = PagedAllocator(total_blocks=16, block_tokens=16)
    blocks = allocator.allocate_tokens("tenant-a/request-1", 37)
    waste = allocator.internal_waste_tokens("tenant-a/request-1", 37)
    print(f"Paged allocation: {blocks} blocks; internal waste={waste} tokens")
    assert blocks == 3 and waste == 11
    allocator.release("tenant-a/request-1")
    assert len(allocator.free) == 16

    rate = speculative_acceptance(5, 0.75, 1000)
    print(f"Simulated speculative acceptance: {rate:.3f}")
    assert 0.70 < rate < 0.80

    samples = [4, 8, 2, 9, 6, 3, 7]
    print(f"Latency sample p50={percentile(samples, .50)}, p95={percentile(samples, .95)}")
    print("All simulator assertions passed.")


if __name__ == "__main__":
    main()

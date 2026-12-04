#!/usr/bin/env python3
"""Session 030: educational distributed-inference topology estimator.
Not a GPU benchmark or a substitute for runtime measurements.
Python 3.10+, standard library only.
"""
from dataclasses import dataclass
from math import ceil

@dataclass(frozen=True)
class Model:
    weight_gib: float
    safe_gpu_gib: float
    gpus: int

def shard_weight_gib(model: Model, tp: int = 1, pp: int = 1) -> float:
    if min(tp, pp) < 1 or tp * pp > model.gpus:
        raise ValueError("tp and pp must be positive and fit within available GPUs")
    # Idealized equal partition; real engines may replicate some tensors.
    return model.weight_gib / (tp * pp)

def dp_replicas(model: Model, tp: int = 1, pp: int = 1) -> int:
    per_replica = tp * pp
    if shard_weight_gib(model, tp, pp) > model.safe_gpu_gib:
        return 0
    return model.gpus // per_replica

def scaling_efficiency(speedup: float, gpu_count: int) -> float:
    if gpu_count <= 0 or speedup < 0:
        raise ValueError("invalid speedup or GPU count")
    return speedup / gpu_count

def rough_collective_events(layers: int, tp: int, pp: int) -> int:
    if min(layers, tp, pp) < 1:
        raise ValueError("all values must be positive")
    # Illustrative count only: one synchronization point per layer for TP,
    # plus one activation boundary per pipeline stage transition per pass.
    return layers * (tp - 1) + (pp - 1)

def topology_score(weight_gib: float, safe_gpu_gib: float, tp: int, pp: int,
                   comm_penalty: float = 0.02) -> float:
    """Toy score: feasibility first, then shard headroom minus communication proxy."""
    if tp < 1 or pp < 1 or comm_penalty < 0:
        raise ValueError("invalid topology parameters")
    shard = weight_gib / (tp * pp)
    if shard > safe_gpu_gib:
        return float("-inf")
    headroom = (safe_gpu_gib - shard) / safe_gpu_gib
    comm = comm_penalty * (tp - 1)
    pipeline = 0.01 * (pp - 1)
    return headroom - comm - pipeline

def main():
    m = Model(weight_gib=140.0, safe_gpu_gib=68.0, gpus=4)
    print("Session 030 — distributed inference estimator")
    print(f"Model weights: {m.weight_gib:.1f} GiB; safe/GPU: {m.safe_gpu_gib:.1f} GiB")
    for tp, pp in [(1,1), (2,1), (4,1), (2,2), (1,4)]:
        shard = shard_weight_gib(m, tp, pp)
        feasible = shard <= m.safe_gpu_gib
        print(f"TP={tp} PP={pp}: ideal shard={shard:.1f} GiB/GPU "
              f"feasible={feasible} replicas={dp_replicas(m,tp,pp)} "
              f"collective_proxy={rough_collective_events(32,tp,pp)}")
    print(f"4-GPU speedup 2.8x => efficiency {scaling_efficiency(2.8,4):.1%}")
    assert abs(shard_weight_gib(m, 4, 1) - 35.0) < 1e-9
    assert shard_weight_gib(m, 2, 1) > m.safe_gpu_gib
    assert dp_replicas(m, 4, 1) == 1
    assert dp_replicas(m, 2, 1) == 0
    assert abs(scaling_efficiency(2.8, 4) - 0.7) < 1e-9
    assert rough_collective_events(32, 1, 1) == 0
    assert topology_score(140, 68, 4, 1) > float("-inf")
    try:
        shard_weight_gib(m, 8, 1)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid topology was accepted")
    print("All core assertions passed.")
if __name__ == "__main__":
    main()

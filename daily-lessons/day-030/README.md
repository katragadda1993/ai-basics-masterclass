# Session 030 — LLM Serving Frameworks and Distributed Inference

**Phase 5 · Transformers and Generative AI · 60-minute masterclass**

## Continuity and central question

Session 029 covered prefill/decode, KV-cache sizing, continuous batching, paged allocation and speculative decoding. This lesson moves from a single serving process to a distributed model deployment.

**Central question:** When a model does not fit on one GPU—or one GPU cannot meet the required throughput—how should weights, computation, requests and KV cache be distributed across devices and nodes?

The goal is not to memorize framework flags. It is to understand the topology, communication cost, failure domains and operational contracts underneath vLLM, Hugging Face serving and NVIDIA TensorRT-LLM.

## Learning objectives

By the end, you should be able to:
1. Distinguish data, tensor, pipeline, expert and context parallelism.
2. Explain why tensor parallelism requires frequent collectives.
3. Identify pipeline bubbles and stage imbalance.
4. Choose a starting topology from model size, GPU memory, interconnect and workload.
5. Explain distributed KV-cache ownership and transfer.
6. Understand prefill/decode disaggregation and its trade-offs.
7. Compare serving frameworks by execution model rather than brand.
8. Design health, timeout, recovery and observability contracts for distributed inference.
9. Build a topology/cost simulator and interpret its limits.
10. Apply deterministic and agentic architecture patterns around a distributed serving control plane.

## 60-minute plan

| Time | Topic |
|---|---|
| 0–6 min | Recap and deployment problem |
| 6–17 min | Parallelism strategies |
| 17–27 min | Communication and topology |
| 27–36 min | KV ownership and disaggregation |
| 36–49 min | Python topology simulator |
| 49–56 min | Framework and production architecture |
| 56–60 min | Review |

## 1. Start with the deployment constraints

A model-serving deployment has at least four independent constraints:

- **Capacity:** weights, activations, workspaces and KV cache must fit.
- **Compute:** available arithmetic throughput must meet the workload.
- **Communication:** GPUs/nodes must exchange partial results fast enough.
- **Service objectives:** TTFT, inter-token latency (ITL), throughput, availability and cost must meet targets.

Do not size a cluster from parameter count alone. Weight memory is only one part of runtime memory. KV cache grows with active sequences and cached tokens; temporary buffers, graph captures and allocator headroom also matter.

A practical order is:
1. Establish a single-GPU baseline if the model fits.
2. Measure memory and latency at representative context/concurrency.
3. Add the minimum parallelism needed for capacity or throughput.
4. Measure communication and tail latency.
5. Compare against additional independent replicas.

## 2. The five main parallelism strategies

### A. Data parallelism (DP)

Replicate the model on multiple GPU groups. Route different requests to different replicas.

`request → replica 0 | replica 1 | replica 2`

**Best starting point:** the model fits on one replica and aggregate request throughput is the goal.

Advantages:
- Requests are mostly independent across replicas.
- Scales throughput and availability.
- Avoids per-layer collectives between replicas.

Trade-offs:
- Replicates model weights, increasing total cluster memory.
- A single oversized model still may not fit on one replica.
- Load balancing must account for prompt length, generation length and KV occupancy.

DP is not the same as training data parallelism. Here we are discussing inference request replication.

### B. Tensor parallelism (TP)

Split matrix operations/weights across GPUs. Each GPU computes a shard, then ranks exchange partial results using collectives such as all-reduce or all-gather.

Conceptually:

`X × W = combine(X × W_0, X × W_1, ...)`

**Best starting point:** a model needs multiple GPUs within a node, and the GPUs have a fast peer interconnect.

Advantages:
- A layer's weights and computation are distributed.
- Can serve a model that does not fit on one GPU.
- Often useful at low or moderate batch sizes.

Trade-offs:
- Communication occurs repeatedly through layers.
- Collective latency and bandwidth can dominate.
- Topology and supported head/shard divisibility matter.
- Cross-node TP is often more communication-sensitive than intra-node TP.

### C. Pipeline parallelism (PP)

Partition layers into sequential stages. Activations move from one stage to the next.

`GPU0: layers 0–7 → GPU1: layers 8–15 → GPU2: layers 16–23`

**Best starting point:** the model is too large for one node or layer groups can be partitioned across devices with manageable boundary traffic.

Advantages:
- Less frequent communication than TP (mainly at stage boundaries).
- Can span nodes.
- Each GPU owns a subset of layers.

Trade-offs:
- Pipeline bubbles when stages wait for work.
- Uneven layer/runtime costs cause imbalance.
- A single autoregressive sequence still traverses stages for each decode step.
- More stages can increase latency and orchestration complexity.

### D. Expert parallelism (EP)

For a Mixture-of-Experts (MoE) model, distribute expert networks across devices. A router selects experts for each token; tokens are dispatched to the devices that own those experts.

Advantages:
- Experts need not all be replicated on every GPU.
- Can scale large sparse expert sets.

Trade-offs:
- All-to-all communication and token dispatch.
- Expert load imbalance and hot spots.
- Routing capacity/overflow policies affect quality and throughput.

EP is relevant to MoE models, not a generic substitute for TP.

### E. Context/sequence parallelism

Distribute work associated with long input sequences across devices. Exact support and naming differ by model and runtime.

Useful when long-context prefill or attention memory/compute is the bottleneck. It introduces communication and partition constraints; it is not automatically a decode-throughput optimization.

## 3. Choosing a topology: worked examples

| Situation | Sensible first experiment | Why |
|---|---|---|
| Model fits on one GPU; many independent users | DP replicas | Scale request throughput |
| Model exceeds one GPU but fits in one node | Intra-node TP | Fast GPU interconnect can reduce collective cost |
| Model spans several nodes | TP within node + PP across nodes | Keep frequent collectives local where possible |
| MoE model with many experts | EP or hybrid TP×EP | Place experts across devices |
| Very long prompts dominate TTFT | Context/prefill optimization | Target the prefill bottleneck |
| Prefill hurts ongoing decode ITL | Consider disaggregated prefill/decode | Separate resource pools, if transfer overhead is justified |

These are starting hypotheses, not universal rules. Hardware topology, model architecture, runtime support and benchmark results decide.

### A simple memory feasibility check

Suppose a model has 140 GiB of weights in the chosen runtime representation. A GPU has 80 GiB, but only 68 GiB is safely available after runtime/headroom. A single GPU cannot hold the weights.

A TP=2 placement might put roughly 70 GiB of weights per rank, still above the 68 GiB budget. TP=4 gives a rough 35 GiB per rank, leaving more space for KV cache and workspaces.

This is only a rough capacity illustration. Actual shard sizes are not always perfectly even, and replicated tensors, embeddings, workspace and communication buffers consume memory too. Verify the engine's real memory report.

## 4. Communication is part of the algorithm

A distributed model is not just a model split across GPUs. It is a communication schedule.

Common collectives:
- **All-reduce:** combine values across ranks and distribute the result.
- **All-gather:** collect shards so each rank receives the combined tensor.
- **Reduce-scatter:** reduce and distribute chunks.
- **All-to-all:** exchange different chunks between ranks, common in MoE dispatch.

A useful mental model:

`step time ≈ compute time + communication time + synchronization/wait time`

This is not an exact additive performance model because communication and compute can overlap. It is a checklist for bottleneck analysis.

The physical path matters:
- Same GPU: local memory.
- Same node: PCIe or NVLink/NVSwitch, depending on system.
- Different nodes: NIC and network fabric, often with higher latency.

Do not assume the GPU count alone predicts speedup. Compare measured scaling efficiency:

`scaling_efficiency = measured_speedup / ideal_speedup`

For 4 GPUs, if throughput is 2.8× a one-GPU baseline, efficiency is 70%.

## 5. Distributed KV cache and prefill/decode disaggregation

In a TP deployment, each rank commonly owns a shard of the KV cache corresponding to its attention partition. Exact layout depends on model architecture and runtime.

The scheduler must know:
- Which worker/rank owns each request's cache blocks.
- Whether a prefix is reusable under the exact model/tokenizer/adapter/position contract.
- How to release blocks after cancellation or completion.
- How to recover if one worker fails.
- Whether a cache transfer is complete and belongs to the right request/tenant.

### Disaggregated serving

Session 029 introduced prefill and decode as different workloads. A disaggregated deployment runs them on separate worker pools:

`Client → Prefill pool → KV transfer → Decode pool → streamed tokens`

Potential benefits:
- Independently scale prompt processing and token generation.
- Reduce interference between large prefill jobs and latency-sensitive decode jobs.
- Use different hardware/parallelism for each phase.

Costs and risks:
- KV transfer consumes network bandwidth and adds latency.
- Cache layout may need conversion between parallelism configurations.
- More services, queues and failure modes.
- Requires robust request correlation, cancellation and cleanup.
- Not worthwhile for every model or workload.

Use it when measured interference and service objectives justify the extra complexity.

## 6. Framework landscape: compare execution models

Framework capabilities change quickly; verify the exact release, model support and hardware matrix before deployment.

| Framework | What to understand | Good evaluation question |
|---|---|---|
| vLLM | Paged KV management, continuous batching, TP/PP and distributed executor options | Does this model/topology meet TTFT, ITL and throughput targets? |
| Hugging Face Transformers serving/continuous batching | Model integration, continuous batching, distributed configuration and supported TP plans | Is the model architecture supported by the selected execution path? |
| Hugging Face TGI | Serving-oriented runtime and supported tensor-parallel configurations | Is the required model/runtime path supported and maintained for the deployment? |
| NVIDIA TensorRT-LLM | Optimized engines/kernels, TP/PP/EP and NVIDIA deployment ecosystem | Does engine build/optimization improve end-to-end workload performance enough to justify build and operational cost? |
| Triton + TensorRT-LLM backend | Serving orchestration and multi-GPU backend deployment | How will model instances, ranks, health and rollout be managed? |

A framework is not a topology. The same parallelism concept can be implemented differently across runtimes. Avoid copying a command line from one version into another without checking its documentation.

## 7. Hands-on lab: distributed topology and communication estimator

Run:

```bash
cd daily-lessons/day-030
python lab.py
```

Python 3.10+, standard library only.

The lab is an educational estimator, not a GPU performance predictor. It models:
- Approximate per-rank weight placement for TP and PP.
- A simple DP replica capacity calculation.
- Communication-event counts for illustrative TP/PP layouts.
- Ideal versus measured speedup and scaling efficiency.
- A toy topology cost score using explicit user-supplied assumptions.
- Validation of invalid configurations.

### Worked simulator example

Assume:
- 140 GiB model weights.
- 68 GiB safe weight budget per GPU.
- 4 GPUs in one node.

A rough TP=2 shard is 70 GiB/GPU and fails the budget. TP=4 is about 35 GiB/GPU and passes the simplified weight-only test.

If a 4-GPU deployment delivers 2.8× baseline throughput:

`efficiency = 2.8 / 4 = 0.70 = 70%`

The lab makes assumptions visible so they can be changed rather than hidden inside a magic score.

### Exercises
1. Change safe GPU memory from 68 GiB to 32 GiB.
2. Compare TP=4 with TP=2 × PP=2.
3. Increase the assumed communication penalty and observe topology ranking.
4. Add a separate DP replica count.
5. Model an MoE expert-placement constraint.
6. Add a failure of one rank and define whether the request fails, retries or is rescheduled.
7. Extend the simulator with a KV-cache budget after reserving weights and workspaces.
8. Write a benchmark plan for prompt lengths 128/2K/16K and output lengths 64/512.

## 8. Production distributed-serving architecture

```mermaid
flowchart TD
 A[Client / agent runtime] --> B[Authenticated API gateway]
 B --> C[Admission, quotas and deadlines]
 C --> D[Model/topology router]
 D --> E[Distributed coordinator]
 E --> F[TP / PP / EP worker group]
 F --> G[KV ownership and block manager]
 E --> H[Health and rank monitor]
 G --> I[KV transfer / cache connector]
 I --> J[Decode worker group]
 J --> K[Streaming response gateway]
 K --> A
 E --> L[Metrics, traces and audit]
 F --> L
 G --> L
 H --> L
```

### Component boundaries

- **Gateway:** authentication, tenant identity, request contract and streaming.
- **Admission controller:** quotas, deadlines, overload rejection and priority.
- **Topology router:** selects an approved model deployment; it does not invent GPU placement.
- **Coordinator:** starts/coordinates rank groups and tracks distributed request lifecycle.
- **Workers:** execute model partitions; no worker independently changes global policy.
- **KV manager/connector:** owns cache allocation, transfer, reference counts and cleanup.
- **Health monitor:** tracks rank liveness, collective timeouts and node state.
- **Telemetry:** correlated traces across gateway, coordinator, ranks and cache transfer.

### Seven agent architecture patterns

| Pattern | Application |
|---|---|
| Deterministic workflow | Validate → admit → route → execute → verify completion → release |
| Single agent + typed tools | Read-only capacity/benchmark query tools |
| Router-specialist | Route workload classes to approved model deployments |
| Planner-executor-verifier | Plan benchmark, execute bounded run, independently validate metrics |
| Supervisor-worker | Coordinate benchmark workers or model replicas |
| Event-driven | Queue, worker-health, completion, cancellation and recovery events |
| Human-in-the-loop | Approve topology/model rollout and capacity-policy changes |

### State and memory

Keep distinct:
1. Agent conversation state.
2. Request lifecycle state.
3. Distributed rank/coordinator state.
4. KV-cache ownership and transfer state.
5. Model/engine/tokenizer/adapter registry.
6. Benchmark artifacts and deployment manifests.

Use a request ID and trace ID across all ranks and services. Cache identity must include tenant/security scope and the exact model, tokenizer, adapter and positional configuration. Never infer cache ownership from a user-supplied string.

### Security and reliability

- Authenticate at the gateway; propagate signed workload identity to workers.
- Restrict workers to approved model artifacts and communication peers.
- Encrypt traffic and protect cache-transfer channels.
- Treat prompts, retrieved content and model outputs as untrusted.
- Enforce quotas and GPU budgets outside the LLM.
- Use collective timeouts; detect rank loss rather than waiting forever.
- Make cancellation propagate to every rank and cache owner.
- Use bounded retries; do not retry non-idempotent side effects blindly.
- Drain workers before rollout and validate the full rank group before admission.
- Preserve enough state to diagnose a failed distributed request without logging private prompts by default.

### Evaluation and observability

Benchmark the full service, not just a kernel:
- TTFT p50/p95/p99.
- ITL/TPOT p50/p95/p99.
- End-to-end latency and queue delay.
- Input/output tokens per second.
- Per-rank GPU utilization and memory high-water mark.
- Collective duration and timeout count.
- Network bytes, bandwidth and transfer latency.
- KV allocation/transfer failures and leaked blocks.
- Rank restarts, cancellations and request failures.
- Cost per million tokens and cost per successful task.

Compare configurations at matched workload, model revision, decoding settings and service-level objectives. Report quality and failure rate alongside speed.

## 9. Five review questions

1. When is data parallelism preferable to tensor parallelism for inference?
2. Why can tensor parallelism become slower when GPUs communicate over a weak interconnect?
3. What causes pipeline bubbles, and how can stage imbalance make them worse?
4. Why does disaggregated prefill/decode need an explicit KV-transfer contract?
5. Which distributed failures should trigger request cancellation rather than blind retry?

## 10. Key terminology

| Term | Meaning |
|---|---|
| Data parallelism | Replicate model; split requests across replicas |
| Tensor parallelism | Split tensor operations/weights across GPUs |
| Pipeline parallelism | Split model layers into sequential stages |
| Expert parallelism | Distribute MoE experts across devices |
| Context parallelism | Distribute long-context computation |
| Collective | Coordinated communication among ranks |
| All-reduce | Reduce values and distribute result |
| All-gather | Gather shards across ranks |
| Pipeline bubble | Idle time between pipeline stages |
| Disaggregated serving | Separate prefill and decode worker pools |
| Rank | One process/device participant in a distributed group |
| Scaling efficiency | Measured speedup divided by ideal speedup |

## 11. Trustworthy references

1. [vLLM — Parallelism and Scaling](https://docs.vllm.ai/en/latest/serving/parallelism_scaling/)
2. [vLLM — Disaggregated Prefill](https://docs.vllm.ai/en/latest/features/disagg_prefill/)
3. [Hugging Face Transformers — Continuous Batching](https://huggingface.co/docs/transformers/en/continuous_batching)
4. [Hugging Face Transformers — Tensor Parallelism for Inference](https://huggingface.co/docs/transformers/perf_infer_gpu_multi)
5. [Hugging Face TGI — Tensor Parallelism](https://huggingface.co/docs/text-generation-inference/en/conceptual/tensor_parallelism)
6. [NVIDIA TensorRT-LLM — Parallel Strategies](https://github.com/NVIDIA/TensorRT-LLM/blob/main/docs/source/features/parallel-strategy.md)
7. [NVIDIA TensorRT-LLM — Disaggregated Serving](https://nvidia.github.io/TensorRT-LLM/features/disagg-serving.html)
8. [NVIDIA Triton — TensorRT-LLM Backend](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/tensorrtllm_backend/README.html)

## Takeaways

- DP scales independent requests; TP splits computation within layers; PP splits layers; EP distributes MoE experts.
- Communication topology is part of the model-serving algorithm.
- Use fast intra-node links for communication-heavy TP where possible; benchmark rather than assume.
- Disaggregated prefill/decode can reduce interference but adds KV-transfer and orchestration costs.
- Framework feature support is version- and model-dependent.
- Distributed serving needs explicit rank health, cancellation, cache ownership, timeouts and recovery.
- Optimize verified goodput and tail latency per cost—not GPU count or peak tokens/sec alone.

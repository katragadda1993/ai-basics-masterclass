# Session 029 — Inference Optimization and Serving Systems

**Phase 5 · Transformers and Generative AI · 60-minute masterclass**

## Continuity

Session 028 compared Best-of-N, beam search and MCTS. Those methods spend additional inference compute to improve candidate quality. This lesson changes the question: once a model is selected, how do we serve it efficiently, predictably and safely under concurrent workloads?

**Central question:** How does an autoregressive LLM turn a prompt into tokens, and which serving-system techniques improve throughput, latency and memory efficiency without changing the model's intended behavior?

## Learning objectives

By the end, you should be able to:
1. Separate prefill from autoregressive decode and explain their different bottlenecks.
2. Explain KV-cache memory growth and why cache reuse is request-scoped.
3. Distinguish latency, throughput, time-to-first-token (TTFT) and inter-token latency (ITL).
4. Explain continuous batching and why finished requests should release slots promptly.
5. Describe PagedAttention-style block allocation and fragmentation reduction.
6. Explain speculative decoding and its acceptance/correctness condition.
7. Compare quantization trade-offs for weights and KV cache.
8. Design a serving benchmark and interpret p50/p95 metrics.
9. Define safe component boundaries for a multi-tenant inference service.
10. Apply reusable agent architecture patterns around inference operations.

## 60-minute plan

| Time | Topic |
|---|---|
| 0–6 min | Serving lifecycle and metrics |
| 6–16 min | Prefill, decode and KV cache |
| 16–26 min | Batching and paged KV memory |
| 26–34 min | Speculative decoding and quantization |
| 34–48 min | Hands-on serving simulator |
| 48–56 min | Production architecture |
| 56–60 min | Review |

## 1. The serving lifecycle

A decoder-only model receives input tokens and predicts the next token repeatedly.

`Prompt → tokenize → prefill → sample token → decode → … → stop`

There are two distinct computational phases.

### Prefill

The model processes the prompt tokens, builds their hidden representations and populates attention key/value state. Prompt tokens can generally be processed in parallel within each layer, subject to causal masking.

Prefill cost grows with prompt length. It often stresses matrix-multiplication throughput and memory bandwidth.

### Decode

The model generates one new token per sequence step. At each step, it consumes the new token and attends to cached keys/values from previous positions. Decode is sequential across generated tokens and is frequently memory-bandwidth sensitive, especially at small batch sizes.

Do not assume one phase is always the bottleneck. Model size, prompt length, batch size, hardware and kernel implementation all matter.

## 2. KV cache: what is stored and why?

For each Transformer layer, attention computes keys and values. During autoregressive generation, previous token K/V tensors can be reused rather than recomputed.

For a conventional multi-head attention model, approximate KV memory in bytes is:

`KV_bytes = 2 * layers * active_sequences * cached_tokens * KV_heads * head_dimension * bytes_per_element`

Where:
- `layers`: number of Transformer layers
- `active_sequences`: concurrent sequences
- `cached_tokens`: cached tokens per sequence
- `KV_heads`: number of key/value heads
- `head_dimension`: dimension per KV head
- `bytes_per_element`: storage size (for example, 2 for BF16)
- The leading factor of 2 accounts for keys and values.

**Worked example:** 32 layers, 8 active sequences, 4,096 cached tokens, 8 KV heads, head dimension 128, BF16 (2 bytes):

[
2	imes32	imes8	imes4096	imes8	imes128	imes2
= 17,179,869,184	ext{ bytes}
]

That is approximately 4 GiB (binary units), before allocator overhead and other model/runtime memory. This illustrates why serving capacity must account for sequence length and concurrency, not just model weights.

Grouped-query attention reduces KV heads relative to query heads and can substantially reduce cache size.

### Cache isolation and correctness

A cache is valid only for the exact compatible request prefix and model configuration. Scope it by tenant, request/session, model revision, adapter, tokenizer and relevant positional/attention settings. Never allow one tenant's private prefix cache or KV state to be exposed to another tenant.

## 3. Serving metrics: latency is not throughput

| Metric | Definition |
|---|---|
| TTFT | Time from request arrival to first generated token |
| ITL | Time between successive generated tokens |
| End-to-end latency | Time until the response completes |
| Throughput | Tokens or requests completed per unit time |
| Queue time | Time waiting before execution |
| p50 / p95 / p99 | Median and tail latency percentiles |
| Goodput | Work completed while meeting service objectives |

A system can increase aggregate throughput while worsening an individual request's latency. Always report both throughput and latency under a stated workload.

For streaming systems, report TTFT and ITL separately; a single average latency hides user-visible pauses.

## 4. Batching strategies

### Static batching

Wait for a fixed batch, execute it, then start another batch.

Advantages: simple scheduling and efficient regular execution.

Disadvantages: requests with different prompt/output lengths waste slots; new requests wait for the batch to finish.

### Continuous batching

At each scheduling iteration, completed sequences leave and waiting requests can enter available capacity. This is sometimes called iteration-level scheduling.

Advantages:
- Better utilization with variable-length generations.
- Less waiting for a whole batch to finish.
- Improved aggregate throughput under mixed workloads.

Trade-offs:
- More complex scheduler and memory management.
- Admission control and fairness become important.
- Poor scheduling can create tail-latency or starvation problems.

## 5. Paged KV cache and fragmentation

A naive allocator may reserve one contiguous maximum-length KV region per request. If requests have different lengths, this wastes memory and can fragment available space.

PagedAttention-style designs divide KV storage into fixed-size blocks and maintain a mapping from each sequence's logical token blocks to physical memory blocks.

`sequence logical blocks → block table → physical KV blocks`

Benefits:
- Allocate blocks as tokens arrive.
- Reuse capacity after a request finishes.
- Reduce external fragmentation.
- Support controlled sharing of immutable prefix blocks where safe.

Costs and caveats:
- Block tables and indirection add complexity.
- Block size affects internal fragmentation.
- Copy-on-write and reference counting are needed for shared prefixes.
- PagedAttention is an implementation technique, not a guarantee of lower latency for every workload.

Primary reference: Kwon et al., *Efficient Memory Management for Large Language Model Serving with PagedAttention* (SOSP 2023).

## 6. Speculative decoding

A smaller draft model proposes several tokens. The target model verifies the proposal in a way that preserves the target model's output distribution when the algorithm is implemented correctly.

Conceptually:
1. Draft model proposes a short token block.
2. Target model evaluates the proposed block.
3. Accepted tokens are emitted.
4. On a rejection, the algorithm samples a correction according to the target/draft distributions.
5. Continue with another draft block.

The speedup depends on draft quality, acceptance rate, verification cost, hardware and batch shape. It is not guaranteed. Speculative decoding is an algorithmic optimization; approximate shortcuts that simply trust draft tokens can change the output distribution.

Reference: Leviathan et al., *Fast Inference from Transformers via Speculative Decoding* (ICML 2023).

## 7. Quantization for serving

Quantization represents weights or activations with fewer bits.

| Format family | Typical trade-off |
|---|---|
| FP16/BF16 | Higher memory than low-bit formats; broad hardware support |
| INT8 | Lower weight memory; accuracy and kernel behavior depend on method |
| 4-bit weight-only | Large weight-memory reduction; quality and speed are workload-dependent |
| KV-cache quantization | Reduces cache memory; adds quantization/dequantization and quality trade-offs |

Quantization is not simply “smaller is faster.” Kernel support, scale granularity, outliers, sequence length and batch size matter. Evaluate task quality, TTFT, ITL, throughput and peak memory on the target hardware.

## 8. Worked capacity estimate

Suppose a service has a 24 GiB GPU budget available for KV cache after reserving memory for model weights, runtime and safety headroom. With 8 sequences in the worked example, each sequence accounts for 0.5 GiB:

`rough_capacity = 24 GiB / 0.5 GiB per sequence = 48 sequences`

This is only a first-order estimate. Real capacity is constrained by block rounding, variable context lengths, activations, temporary workspaces, fragmentation and scheduler policy. A production admission controller must use measured high-water marks and reserve headroom.oom.

## 9. Hands-on lab: serving and KV-cache simulator

Run:

```bash
cd daily-lessons/day-029
python lab.py
```

Python 3.10+, standard library only.

The lab models:
- KV-cache memory from layer/head/sequence parameters.
- A simple static-batch versus continuous-admission scheduler.
- Fixed-size KV block allocation and release.
- A deterministic speculative-decoding acceptance simulation.
- p50/p95 latency calculations over a synthetic workload.

The simulator is intentionally not a GPU kernel benchmark and does not reproduce a production serving engine. It makes scheduling and memory trade-offs inspectable.

### Exercises

1. Double the number of layers and verify KV memory doubles.
2. Halve KV heads and compare grouped-query cache requirements.
3. Change block size and measure internal waste.
4. Increase output-length variability and compare static versus continuous scheduling.
5. Lower draft acceptance probability and observe speculative-decoding benefit.
6. Add a per-tenant maximum active-sequence quota.
7. Add queue deadlines and reject requests that cannot meet the service objective.
8. Report p50 and p95 separately for TTFT and completion latency.

## 10. Production serving architecture

```mermaid
flowchart TD
    A[Client / agent runtime] --> B[Authentication and quota]
    B --> C[Typed request validation]
    C --> D[Admission and deadline controller]
    D --> E[Continuous batch scheduler]
    E --> F[Model worker]
    F --> G[KV block manager]
    F --> H[Tokenizer and sampler]
    H --> I[Streaming response gateway]
    I --> A
    E --> J[Metrics and trace pipeline]
    F --> J
    G --> J
    D --> K[Cancellation and recovery]
```

### Component boundaries

- **Gateway:** authentication, tenant identity, request validation and streaming.
- **Admission controller:** quotas, deadlines, priority and overload rejection.
- **Scheduler:** batching, fairness, preemption policy and queue management.
- **Model worker:** forward passes and decoding kernels.
- **KV manager:** allocation, block mapping, reclamation and safe prefix reuse.
- **Sampler:** temperature/top-k/top-p, stop conditions and deterministic seed policy.
- **Telemetry:** traces, metrics, redaction and audit events.

The LLM must not grant itself GPU quota, change tenant limits or bypass admission policy.

### Agent architecture patterns

| Pattern | Serving application |
|---|---|
| Deterministic workflow | Validate → admit → schedule → generate → stream → release |
| Single agent + typed tools | Agent calls an inference endpoint with a bounded request contract |
| Router-specialist | Route by model capability, modality or latency class |
| Planner-executor-verifier | Plan work, execute inference, verify output contract |
| Supervisor-worker | Coordinate independent model workers or evaluation jobs |
| Event-driven | Queue arrivals, completion, cancellation and recovery events |
| Human-in-the-loop | Approve model/adapter rollout and exceptional quota changes |

Use the simplest architecture that satisfies the workload. Multi-agent orchestration does not improve kernel efficiency; serving optimization belongs in deterministic infrastructure.

### State and memory

Keep separate:
- Conversation history.
- Request execution state.
- Model KV cache.
- Prefix cache.
- Scheduler queue state.
- Model/adapter registry state.

Persist only what is needed for recovery and audit. KV cache is ephemeral execution state unless a carefully designed, encrypted and access-controlled cache persistence layer is explicitly required.

### Security and reliability

- Authenticate every request and derive tenant identity server-side.
- Enforce model allowlists, input/output limits and per-tenant quotas.
- Treat prompts and retrieved content as untrusted data.
- Isolate KV and prefix caches across security boundaries.
- Propagate cancellation and deadlines.
- Use bounded queues and overload shedding.
- Version model, tokenizer, adapter and decoding configuration.
- Use health checks, worker draining and safe rollout/rollback.
- Never log raw private prompts by default; redact or hash identifiers and enforce retention.

### Evaluation and observability

Benchmark a matrix of prompt lengths, output lengths, concurrency levels and model configurations.

Track:
- TTFT p50/p95/p99.
- ITL p50/p95/p99.
- End-to-end latency.
- Queue delay and rejection rate.
- Input/output tokens per second.
- Active sequences and KV blocks.
- KV allocation failures and fragmentation.
- GPU utilization and memory high-water mark.
- Speculative acceptance rate.
- Quality/regression metrics for quantized or adapted models.
- Cost per million tokens and cost per successful task.

Use open-loop and closed-loop load tests thoughtfully; closed-loop clients can hide overload because they submit fewer requests as latency rises.

## 11. Five review questions

1. Why are prefill and decode bottlenecks different?
2. How does the KV-cache memory formula change with KV-head count and context length?
3. What does continuous batching improve, and what new scheduling risks does it introduce?
4. Why does speculative decoding need target-model verification to preserve the target distribution?
5. Why must TTFT, ITL, throughput and p95 latency be reported separately?

## 12. Key terminology

| Term | Meaning |
|---|---|
| Prefill | Processing prompt tokens and populating KV state |
| Decode | Autoregressive generation of new tokens |
| KV cache | Stored attention keys and values |
| TTFT | Time to first generated token |
| ITL | Inter-token latency |
| Continuous batching | Iteration-level admission/removal of sequences |
| PagedAttention | Block-based KV memory management |
| Fragmentation | Memory capacity unavailable due to allocation layout |
| Speculative decoding | Draft proposals verified by a target model |
| Quantization | Lower-bit numerical representation |
| Admission control | Decide whether a request can safely enter the service |
| Goodput | Throughput meeting service-level objectives |

## 13. References

1. [PagedAttention / vLLM — SOSP 2023](https://arxiv.org/abs/2309.06180)
2. [Speculative Decoding — ICML 2023](https://arxiv.org/abs/2211.17192)
3. [vLLM documentation](https://docs.vllm.ai/)
4. [Hugging Face Text Generation Inference](https://huggingface.co/docs/text-generation-inference/index)
5. [TensorRT-LLM documentation](https://nvidia.github.io/TensorRT-LLM/)
6. [FlashAttention](https://arxiv.org/abs/2205.14135)
7. [Kwon et al., PagedAttention paper](https://dl.acm.org/doi/10.1145/3600006.3613165)

## Takeaways

- Prefill and decode have different performance characteristics.
- KV cache is often a major concurrency and memory constraint.
- Continuous batching improves utilization but requires careful admission and fairness.
- Paged KV allocation reduces waste but introduces allocator complexity.
- Speculative decoding can reduce decode latency while preserving target-model sampling only when verification is correctly implemented.
- Quantization must be evaluated for both quality and serving performance.
- Production success is measured by goodput, tail latency, reliability and cost—not peak tokens/sec alone.

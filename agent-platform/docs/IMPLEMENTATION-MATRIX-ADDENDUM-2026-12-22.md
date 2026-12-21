# Implementation matrix addendum — 2026-12-22

| Capability | Status | Evidence / limitation |
|---|---|---|
| Ollama reasoning-control metadata: explicit disabled state | implemented | `thinking.values: [false]` now maps to unsupported; true/named levels map to supported. This is metadata evidence only, not proof of API parameter acceptance. |
| Ollama reasoning metadata regression coverage | authored; runtime pending | Four cases cover false-only, true-only, named levels and mixed false-plus-level values in `tests/test_ollama_capability_probe.py`. |
| Live Ollama reasoning parameter contract | planned | No harmless `/api/chat` request has been executed to prove the selected model accepts a specific `think` value. |

The source and test commits are `0f120e0d3c299c82af6fc81e85f2f626d46cda4a` and `e188c3dedd038d839b1affa2f55b029e7bee074c`. Runtime tests were not available in the GitHub connector environment. See [session record](SESSION-2026-12-22-ollama-reasoning-control.md).

"""Provider-neutral capability profile with explicit evidence provenance.

A configured endpoint is not assumed to implement every feature of a familiar API.
Only capabilities returned by a provider probe are marked observed; unsupported and
unknown remain distinct so orchestration can choose safe fallbacks.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Literal

Evidence = Literal["observed", "declared", "unknown", "unsupported"]


@dataclass(frozen=True, slots=True)
class Capability:
    supported: bool | None
    evidence: Evidence
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ModelCapabilities:
    provider: str
    model_id: str
    protocol: str
    context_length: int | None
    output_limit: int | None
    chat_completions: Capability
    responses_api: Capability
    tool_calling: Capability
    parallel_tool_calls: Capability
    structured_output: Capability
    streaming: Capability
    reasoning_controls: Capability
    cancellation: Capability
    token_accounting: Capability

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible, credential-free capability record."""
        return asdict(self)

    def profile_hash(self) -> str:
        """Return a stable digest for cache keys and benchmark provenance.

        The hash covers the complete evidence record, not just support flags,
        so a declared-to-observed transition invalidates stale consumers.
        """
        canonical = json.dumps(
            self.to_dict(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()


def unknown(provider: str, model_id: str, protocol: str) -> ModelCapabilities:
    """Construct a conservative profile; unknown never means supported."""
    item = Capability(None, "unknown", "Not probed")
    return ModelCapabilities(
        provider=provider,
        model_id=model_id,
        protocol=protocol,
        context_length=None,
        output_limit=None,
        chat_completions=item,
        responses_api=item,
        tool_calling=item,
        parallel_tool_calls=item,
        structured_output=item,
        streaming=item,
        reasoning_controls=item,
        cancellation=item,
        token_accounting=item,
    )


def ollama_profile(model_id: str, payload: object) -> ModelCapabilities:
    """Map Ollama /api/show metadata without overstating runtime guarantees."""
    if not isinstance(payload, dict):
        raise ValueError("Ollama model metadata must be an object")
    capabilities = payload.get("capabilities", [])
    if not isinstance(capabilities, list) or any(not isinstance(v, str) for v in capabilities):
        raise ValueError("Ollama capabilities must be a list of strings")
    names = set(capabilities)
    model_info = payload.get("model_info", {})
    if not isinstance(model_info, dict):
        raise ValueError("Ollama model_info must be an object")

    # bool is a subclass of int in Python; reject it explicitly so malformed
    # metadata cannot accidentally become a one-token context limit.
    ctx_values = [
        value
        for key, value in model_info.items()
        if isinstance(key, str)
        and key.endswith(".context_length")
        and isinstance(value, int)
        and not isinstance(value, bool)
        and value > 0
    ]
    tools = "tools" in names
    def declared(yes: bool, detail: str) -> Capability:
        return Capability(yes, "declared", detail)

    def unsupported(detail: str) -> Capability:
        return Capability(False, "observed", detail)

    unknown_cap = Capability(None, "unknown", "Ollama metadata does not establish this behavior")
    return ModelCapabilities(
        provider="ollama",
        model_id=model_id,
        protocol="ollama-native",
        context_length=max(ctx_values) if ctx_values else None,
        output_limit=None,
        chat_completions=unsupported("Native Ollama API; OpenAI Chat Completions not probed"),
        responses_api=unsupported("Responses API not exposed by this native adapter"),
        tool_calling=declared(tools, "Reported by Ollama model metadata; runtime contract test still required"),
        parallel_tool_calls=unknown_cap,
        structured_output=unknown_cap,
        streaming=unknown_cap,
        reasoning_controls=unknown_cap,
        cancellation=unknown_cap,
        token_accounting=unknown_cap,
    )

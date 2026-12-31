"""Privacy-safe, deterministic diagnostic records for agent runs.

This module stores failure metadata, never prompt bodies, tool arguments or credentials.
"""
from __future__ import annotations

import math
import re
from itertools import islice
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Mapping
from uuid import uuid4


class FailureClass(StrEnum):
    MODEL_REASONING = "model_reasoning"
    PROVIDER_PROTOCOL = "provider_protocol"
    CONTEXT_TRUNCATION = "context_truncation"
    RETRIEVAL = "retrieval"
    TOOL_SCHEMA = "tool_schema"
    ORCHESTRATION_STATE = "orchestration_state"
    EXECUTION = "execution"
    VALIDATION = "validation"
    UNKNOWN = "unknown"


_SECRET_KEY = re.compile(r"(authorization|api[_-]?key|token|secret|password|credential)", re.I)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_KEY_VALUE = re.compile(
    r"(?i)(api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*[^\s,;&?#]+"
)
_QUERY_SECRET = re.compile(
    r"(?i)([?&](?:access_token|api_key|apikey|token|client_secret|password)=)[^&#\s]+"
)
_OPAQUE_CREDENTIALS = re.compile(
    r"(?i)\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"npm_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})\b"
)
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_URL_USERINFO = re.compile(r"(https?://)[^/@\s:]+:[^/@\s]+@", re.I)
_PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----.*?"
    r"-----END (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    re.S,
)


def _redact_string(value: str) -> str:
    value = _BEARER.sub("Bearer [REDACTED]", value)
    value = _KEY_VALUE.sub(r"\1=[REDACTED]", value)
    value = _QUERY_SECRET.sub(r"\1[REDACTED]", value)
    value = _URL_USERINFO.sub(r"\1[REDACTED]@", value)
    value = _OPAQUE_CREDENTIALS.sub("[REDACTED]", value)
    value = _JWT.sub("[REDACTED]", value)
    value = _PRIVATE_KEY.sub("[REDACTED PRIVATE KEY]", value)
    return value[:4096]


def redact(value: Any, *, depth: int = 0) -> Any:
    """Redact secret-bearing fields and strings; bound recursive output."""
    if depth > 12:
        return "[depth-limited]"
    if isinstance(value, Mapping):
        # Bound cardinality and key size: untrusted metadata must not create
        # arbitrarily large diagnostic events.
        result: dict[str, Any] = {}
        for key, item in islice(value.items(), 100):
            raw_key = str(key)
            # Token accounting fields are telemetry, not credentials. Keep exact
            # numeric counters visible while redacting bearer and pagination tokens.
            metric_key = raw_key.lower()
            is_token_metric = metric_key in {
                "input_tokens", "output_tokens", "prompt_tokens", "completion_tokens",
                "total_tokens", "cache_tokens", "cached_tokens", "cached_input_tokens",
                "cache_read_input_tokens", "cache_creation_input_tokens",
                "reasoning_tokens", "token_count", "input_token_count", "output_token_count",
            }
            # Preserve only finite, non-negative numeric counters. A string under a
            # telemetry-looking key may still contain a credential or opaque cursor.
            valid_token_metric = (
                is_token_metric
                and isinstance(item, (int, float))
                and not isinstance(item, bool)
                and (isinstance(item, int) or math.isfinite(item))
                and item >= 0
            )
            secret_key = bool(_SECRET_KEY.search(raw_key)) and not valid_token_metric
            safe_key = "[REDACTED]" if secret_key else _redact_string(raw_key)[:256]
            result[safe_key] = (
                item if valid_token_metric
                else "[REDACTED]" if secret_key
                else redact(item, depth=depth + 1)
            )
        if len(value) > 100:
            result["[truncated]"] = f"{len(value) - 100} additional fields omitted"
        return result
    if isinstance(value, (list, tuple)):
        return [redact(v, depth=depth + 1) for v in value[:100]]
    if isinstance(value, str):
        return _redact_string(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else "[non-finite-number]"
    if value is None or isinstance(value, (bool, int)):
        return value
    return f"[unsupported:{type(value).__name__}]"


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    run_id: str
    stage: str
    outcome: str
    failure_class: FailureClass
    provider_id: str | None = None
    model_id: str | None = None
    duration_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: int = 0
    cache_hits: int = 0
    metadata: Mapping[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def create(cls, *, stage: str, outcome: str,
               failure_class: FailureClass = FailureClass.UNKNOWN, **kwargs: Any) -> "DiagnosticTrace":
        return cls(run_id=str(uuid4()), stage=stage[:80], outcome=outcome[:40],
                   failure_class=failure_class, **kwargs)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["failure_class"] = self.failure_class.value
        # Redact the complete serialized record, not metadata alone: stage,
        # outcome, provider/model identifiers can contain URLs or accidental
        # credential-bearing values supplied by adapters.
        safe = redact(data)
        if not isinstance(safe, dict):
            raise TypeError("diagnostic redaction did not return an object")
        return safe


# Error-code matching precedes stage matching: a model gateway can fail because
# of provider framing, tool schemas, retrieval, or orchestration, not only model
# reasoning. Codes are stable identifiers; exception text is never inspected.
_ERROR_RULES: tuple[tuple[tuple[str, ...], FailureClass], ...] = (
    (("tool_call_id_missing", "tool_result_mismatch", "invalid_delta",
      "finish_reason_invalid", "response_shape_invalid", "provider_protocol",
      "http_status", "stream_assembly_error", "provider_error_mapping"),
     FailureClass.PROVIDER_PROTOCOL),
    (("context_length_exceeded", "context_truncated", "token_limit"),
     FailureClass.CONTEXT_TRUNCATION),
    (("tool_arguments_invalid", "tool_schema_invalid", "arguments_parse_error"),
     FailureClass.TOOL_SCHEMA),
    (("retrieval_miss", "symbol_lookup_failed", "index_unavailable"),
     FailureClass.RETRIEVAL),
    (("checkpoint_conflict", "state_transition_invalid", "duplicate_run"),
     FailureClass.ORCHESTRATION_STATE),
    (("command_failed", "subprocess_timeout", "sandbox_denied"),
     FailureClass.EXECUTION),
    (("test_failure", "assertion_failed", "validation_failed"),
     FailureClass.VALIDATION),
    (("model_refusal", "reasoning_failed", "model_output_invalid"),
     FailureClass.MODEL_REASONING),
)

_STAGE_RULES: tuple[tuple[tuple[str, ...], FailureClass], ...] = (
    (("provider", "protocol", "http_status", "invalid_delta"), FailureClass.PROVIDER_PROTOCOL),
    (("context", "token_limit", "truncated"), FailureClass.CONTEXT_TRUNCATION),
    (("retrieval", "index", "symbol_lookup"), FailureClass.RETRIEVAL),
    (("schema", "arguments_invalid", "tool_validation"), FailureClass.TOOL_SCHEMA),
    (("state", "checkpoint", "orchestration"), FailureClass.ORCHESTRATION_STATE),
    (("execution", "subprocess", "command"), FailureClass.EXECUTION),
    (("validation", "test_failure", "assertion"), FailureClass.VALIDATION),
    (("model", "reasoning", "refusal"), FailureClass.MODEL_REASONING),
)


def classify_failure(stage: str, error_code: str | None = None) -> FailureClass:
    """Classify by explicit error code first, then by stage, never exception text."""
    error = (error_code or "").lower()
    for needles, category in _ERROR_RULES:
        if any(item in error for item in needles):
            return category
    key = stage.lower()
    for needles, category in _STAGE_RULES:
        if any(item in key for item in needles):
            return category
    return FailureClass.UNKNOWN

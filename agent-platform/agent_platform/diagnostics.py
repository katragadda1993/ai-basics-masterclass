"""Privacy-safe, deterministic diagnostic records for agent runs.

This module stores failure metadata, never prompt bodies, tool arguments or credentials.
"""
from __future__ import annotations

import re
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
_BEARER = re.compile(r"(?i)\\bBearer\\s+[A-Za-z0-9._~+/=-]+")
_KEY_VALUE = re.compile(
    r"(?i)(api[_-]?key|access[_-]?token|client[_-]?secret|password)\\s*[:=]\\s*[^\\s,;]+"
)
_QUERY_SECRET = re.compile(
    r"(?i)([?&](?:access_token|api_key|apikey|token|client_secret|password)=)[^&#\\s]+"
)
# Recognize common opaque credentials even when they appear in innocently named fields.
_OPAQUE_CREDENTIALS = re.compile(
    r"(?i)\\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"npm_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})\\b"
)
_JWT = re.compile(r"\\beyJ[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\b")
_URL_USERINFO = re.compile(r"(https?://)[^/@\\s:]+:[^/@\\s]+@", re.I)
_PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----.*?"
    r"-----END (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    re.S,
)


def _redact_string(value: str) -> str:
    value = _BEARER.sub("Bearer [REDACTED]", value)
    value = _KEY_VALUE.sub(r"\\1=[REDACTED]", value)
    value = _QUERY_SECRET.sub(r"\\1[REDACTED]", value)
    value = _URL_USERINFO.sub(r"\\1[REDACTED]@", value)
    value = _OPAQUE_CREDENTIALS.sub("[REDACTED]", value)
    value = _JWT.sub("[REDACTED]", value)
    value = _PRIVATE_KEY.sub("[REDACTED PRIVATE KEY]", value)
    return value[:4096]


def redact(value: Any, *, depth: int = 0) -> Any:
    """Redact secret-bearing fields and strings; bound recursive output."""
    if depth > 12:
        return "[depth-limited]"
    if isinstance(value, Mapping):
        return {
            str(k): "[REDACTED]" if _SECRET_KEY.search(str(k)) else redact(v, depth=depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v, depth=depth + 1) for v in value[:100]]
    if isinstance(value, str):
        return _redact_string(value)
    if value is None or isinstance(value, (bool, int, float)):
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
        data["metadata"] = redact(self.metadata)
        return data


def classify_failure(stage: str, error_code: str | None = None) -> FailureClass:
    """Classify from stable stage/error identifiers, never free-form exception text."""
    key = f"{stage}:{error_code or ''}".lower()
    rules = (
        (("provider", "protocol", "http_status", "invalid_delta"), FailureClass.PROVIDER_PROTOCOL),
        (("context", "token_limit", "truncated"), FailureClass.CONTEXT_TRUNCATION),
        (("retrieval", "index", "symbol_lookup"), FailureClass.RETRIEVAL),
        (("schema", "arguments_invalid", "tool_validation"), FailureClass.TOOL_SCHEMA),
        (("state", "checkpoint", "orchestration"), FailureClass.ORCHESTRATION_STATE),
        (("execution", "subprocess", "command"), FailureClass.EXECUTION),
        (("validation", "test_failure", "assertion"), FailureClass.VALIDATION),
        (("model", "reasoning", "refusal"), FailureClass.MODEL_REASONING),
    )
    for needles, category in rules:
        if any(item in key for item in needles):
            return category
    return FailureClass.UNKNOWN

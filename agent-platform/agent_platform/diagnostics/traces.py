"""Privacy-safe metadata-only diagnostics for model/provider and agent failures."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class FailureCategory(StrEnum):
    MODEL_REASONING = "model_reasoning"
    PROVIDER_PROTOCOL = "provider_protocol"
    CONTEXT_TRUNCATION = "context_truncation"
    RETRIEVAL = "retrieval"
    TOOL_SCHEMA = "tool_schema"
    ORCHESTRATION_STATE = "orchestration_state"
    EXECUTION = "execution"
    VALIDATION = "validation"


_SECRET_PATTERNS = (
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer [REDACTED]"),
    (re.compile(r"(?i)\b(Basic)\s+[A-Za-z0-9+/]+={0,2}"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b(cookie|set-cookie|x-api-key|x-goog-api-key|proxy-authorization)\s*[:=]\s*[^\s,;]+"), r"\1=[REDACTED]"),
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|token|password|secret)\s*[:=]\s*[^\s,;]+"), r"\1=[REDACTED]"),
    (re.compile(r"\b(?:sk|gh[pousr]_[A-Za-z0-9]{8,})[A-Za-z0-9_-]*\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"(?i)\b(?:github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|"
                r"xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,})\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)([?&](?:access_token|api_key|apikey|token|client_secret|password)=)[^&#\s]+"), r"\1[REDACTED]"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----.*?"
                r"-----END (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", re.S), "[REDACTED_PRIVATE_KEY]"),
)


def sanitize_error(message: str, *, limit: int = 500) -> str:
    if limit < 1:
        raise ValueError("limit must be positive")
    value = message.replace("\r", " ").replace("\n", " ")
    for pattern, replacement in _SECRET_PATTERNS:
        value = pattern.sub(replacement, value)
    value = re.sub(r"(?i)(https?://)[^/@\s]+@", r"\1[REDACTED]@", value)
    return value[:limit]


@dataclass(frozen=True, slots=True)
class DiagnosticTrace:
    trace_id: str
    task_id: str
    stage: str
    outcome: str
    provider_id: str | None = None
    model_id: str | None = None
    api_protocol: str | None = None
    failure_category: FailureCategory | None = None
    error_code: str | None = None
    error_summary: str | None = None
    latency_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_hit: bool | None = None
    tool_call_count: int = 0
    human_interventions: int = 0
    prompt_version: str | None = None
    config_version: str | None = None

    def __post_init__(self) -> None:
        for name in ("trace_id", "task_id", "stage", "outcome"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value or len(value) > 128:
                raise ValueError(f"{name} must be a non-empty string of at most 128 chars")
        for name in ("latency_ms", "input_tokens", "output_tokens", "tool_call_count", "human_interventions"):
            value = getattr(self, name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                raise ValueError(f"{name} must be a non-negative integer")
        if self.error_summary is not None:
            if not isinstance(self.error_summary, str):
                raise ValueError("error_summary must be a string")
            object.__setattr__(self, "error_summary", sanitize_error(self.error_summary))
        if self.error_code is not None and not isinstance(self.error_code, str):
            raise ValueError("error_code must be a string")
        for name in ("provider_id", "model_id", "api_protocol", "prompt_version", "config_version"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or len(value) > 256):
                raise ValueError(f"{name} must be a string of at most 256 chars")
        if self.failure_category is not None and not isinstance(self.failure_category, FailureCategory):
            raise ValueError("failure_category must be a FailureCategory")
        if self.cache_hit is not None and not isinstance(self.cache_hit, bool):
            raise ValueError("cache_hit must be a boolean")
        if not isinstance(self.tool_call_count, int) or isinstance(self.tool_call_count, bool):
            raise ValueError("tool_call_count must be an integer")
        if not isinstance(self.human_interventions, int) or isinstance(self.human_interventions, bool):
            raise ValueError("human_interventions must be an integer")

    def to_record(self) -> dict[str, Any]:
        # Every free-form field is untrusted: adapters may accidentally place
        # endpoint URLs, credentials, or prompt-derived content in identifiers.
        # Sanitize the complete record, not just exception summaries.
        record = asdict(self)
        for key, value in tuple(record.items()):
            if isinstance(value, str):
                record[key] = sanitize_error(value, limit=256)
        if self.failure_category is not None:
            record["failure_category"] = self.failure_category.value
        return record

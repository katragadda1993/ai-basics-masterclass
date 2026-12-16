"""Semantic validation for approval-review metadata.

JSON Schema checks shape; this module enforces cross-field invariants before
records are persisted or shown to an operator. It deliberately accepts no
raw arguments, credentials, headers, prompts, or tool output.
"""
from __future__ import annotations

import json
import math
import re
from importlib.resources import files
from typing import Any, Mapping

from jsonschema import Draft202012Validator

_SCHEMA_TEXT = files("agent_platform.schemas").joinpath("approval-review-v1.schema.json").read_text(encoding="utf-8")
_SCHEMA = json.loads(_SCHEMA_TEXT)
_VALIDATOR = Draft202012Validator(_SCHEMA)
_MAX_LIFETIME_SECONDS = 15 * 60
# Unix seconds through 9999-12-31T23:59:59Z; rejects absurd integer epochs.
_MAX_TIMESTAMP_SECONDS = 253402300799
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
# This is a conservative display-field denylist, not a general-purpose secret
# scanner. Raw arguments and headers must never enter approval-review records.
_SECRET = re.compile(
    r"(?i)(?:bearer\s+\S+|(?:api[_-]?key|access[_-]?token|password|secret)"
    r"\s*[:=]\s*\S+)"
    r"|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}"
    r"|sk-[A-Za-z0-9_-]{20,}|sk_(?:live|test)_[A-Za-z0-9]{16,}"
    r"|rk_(?:live|test)_[A-Za-z0-9]{16,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}|npm_[A-Za-z0-9]{20,}"
    r"|AIza[0-9A-Za-z_-]{30,}"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)


class ApprovalReviewValidationError(ValueError):
    """Raised when an approval review record is unsafe or inconsistent."""


def validate_approval_review(record: Mapping[str, Any]) -> dict[str, Any]:
    """Return a detached JSON-safe record or reject it before persistence."""
    try:
        detached = json.loads(json.dumps(record, allow_nan=False))
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise ApprovalReviewValidationError("record must contain finite JSON values") from exc

    # bool subclasses int in Python. Reject it explicitly at the trust boundary
    # instead of relying on JSON Schema/Python numeric coercion semantics.
    for field in ("created_at", "expires_at"):
        if type(detached.get(field)) not in (int, float):
            raise ApprovalReviewValidationError(f"{field} must be a numeric timestamp")

    errors = sorted(_VALIDATOR.iter_errors(detached), key=lambda error: list(error.path))
    if errors:
        raise ApprovalReviewValidationError("record does not match approval-review v1 schema")

    created = detached["created_at"]
    expires = detached["expires_at"]
    # Reject non-finite floats and out-of-range epochs before lifetime math.
    # Integers are finite by definition; do not coerce arbitrary-size values.
    if any(type(value) is float and not math.isfinite(value) for value in (created, expires)):
        raise ApprovalReviewValidationError("timestamps must be finite")
    if any(value < 0 or value > _MAX_TIMESTAMP_SECONDS for value in (created, expires)):
        raise ApprovalReviewValidationError("timestamps must be Unix seconds in years 1970–9999")
    lifetime = expires - created
    if lifetime <= 0 or lifetime > _MAX_LIFETIME_SECONDS:
        raise ApprovalReviewValidationError(
            "approval lifetime must be positive and at most 15 minutes"
        )

    for field in ("summary", "destination"):
        value = detached[field]
        if _CONTROL.search(value) or _SECRET.search(value):
            raise ApprovalReviewValidationError(f"{field} contains unsafe display text")
    return detached

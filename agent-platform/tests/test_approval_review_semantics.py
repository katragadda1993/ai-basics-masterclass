"""Semantic approval-review validation regression tests."""
from __future__ import annotations

import pytest

from agent_platform.mcp.approval_review import (
    ApprovalReviewValidationError,
    validate_approval_review,
)


def record() -> dict[str, object]:
    return {
        "schema_version": 1,
        "public_id": "review_0123456789abcdef",
        "server_id": "workspace-tools",
        "tool_name": "write_file",
        "risk": "write",
        "summary": "Update the selected project configuration file",
        "destination": "workspace:project/config.toml",
        "request_digest": "a" * 64,
        "catalog_fingerprint": "b" * 64,
        "created_at": 1_800_000_000.0,
        "expires_at": 1_800_000_300.0,
        "status": "pending",
    }


@pytest.mark.parametrize(
    ("created", "expires"),
    [(100.0, 100.0), (101.0, 100.0), (100.0, 100.0 + 901)],
)
def test_rejects_invalid_or_excessive_lifetime(created: float, expires: float) -> None:
    value = record()
    value["created_at"] = created
    value["expires_at"] = expires
    with pytest.raises(ApprovalReviewValidationError):
        validate_approval_review(value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("summary", "Bearer abc.def"),
        ("summary", "api_key=secret-value"),
        ("destination", "workspace:path" + chr(10) + "forged"),
        ("destination", "password: hunter2"),
        ("summary", "ghp_" + "a" * 32),
        ("summary", "github_pat_" + "a" * 32),
        ("destination", "glpat-" + "a" * 32),
        ("summary", "AKIA" + "A" * 16),
        ("destination", "-----BEGIN PRIVATE KEY-----"),
        ("summary", "xoxb-" + "A" * 20),
        ("destination", "npm_" + "a" * 36),
        ("summary", "AIza" + "A" * 35),
        ("destination", "sk_live_" + "a" * 24),
        ("summary", "rk_test_" + "a" * 24),
    ],
)
def test_rejects_secret_like_or_control_character_display_text(field: str, value: str) -> None:
    value_record = record()
    value_record[field] = value
    with pytest.raises(ApprovalReviewValidationError):
        validate_approval_review(value_record)


def test_returns_detached_json_record() -> None:
    original = record()
    validated = validate_approval_review(original)
    validated["summary"] = "mutated"
    assert original["summary"] == "Update the selected project configuration file"


def test_rejects_non_finite_timestamp() -> None:
    value = record()
    value["created_at"] = float("nan")
    with pytest.raises(ApprovalReviewValidationError):
        validate_approval_review(value)

"""Contract tests for the redacted approval-review schema (no HTTP surface)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).parents[1] / "schemas" / "approval-review-v1.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)


def valid_record() -> dict[str, object]:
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


def test_valid_redacted_review_record_is_accepted() -> None:
    VALIDATOR.validate(valid_record())


@pytest.mark.parametrize(
    "field,value",
    [
        ("risk", "admin"),
        ("status", "executed"),
        ("request_digest", "not-a-digest"),
        ("catalog_fingerprint", "x" * 64),
        ("public_id", "short"),
        ("summary", "x" * 513),
        ("destination", ""),
    ],
)
def test_invalid_review_metadata_is_rejected(field: str, value: object) -> None:
    record = valid_record()
    record[field] = value
    assert list(VALIDATOR.iter_errors(record))


@pytest.mark.parametrize(
    "field,value",
    [
        ("approval_ticket", "bearer-secret"),
        ("arguments", {"token": "secret"}),
        ("authorization", "Bearer secret"),
        ("tool_output", "untrusted server output"),
        ("environment", {"API_KEY": "secret"}),
    ],
)
def test_secret_or_raw_payload_fields_are_rejected(field: str, value: object) -> None:
    record = valid_record()
    record[field] = value
    assert list(VALIDATOR.iter_errors(record))


def test_unknown_fields_are_rejected_not_silently_persisted() -> None:
    record = valid_record()
    record["prompt"] = "untrusted prompt content"
    assert any(error.validator == "additionalProperties" for error in VALIDATOR.iter_errors(record))

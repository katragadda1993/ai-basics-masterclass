from __future__ import annotations

import pytest

from agent_platform.mcp.approval_review import (
    ApprovalReviewValidationError,
    validate_approval_review,
)


def valid_record() -> dict[str, object]:
    return {
        "schema_version": 1,
        "public_id": "approval_public_123",
        "server_id": "local-test",
        "tool_name": "write_item",
        "risk": "write",
        "summary": "Write one item",
        "destination": "local workspace",
        "request_digest": "a" * 64,
        "catalog_fingerprint": "b" * 64,
        "created_at": 100.0,
        "expires_at": 200.0,
        "status": "pending",
    }


@pytest.mark.parametrize("field", ["created_at", "expires_at"])
@pytest.mark.parametrize("value", [True, False])
def test_boolean_timestamp_is_rejected_before_schema_validation(
    field: str, value: bool
) -> None:
    record = valid_record()
    record[field] = value

    with pytest.raises(
        ApprovalReviewValidationError,
        match=rf"{field} must be a numeric timestamp",
    ):
        validate_approval_review(record)


@pytest.mark.parametrize("field", ["created_at", "expires_at"])
def test_arbitrarily_large_integer_timestamp_does_not_leak_overflow(
    field: str,
) -> None:
    record = valid_record()
    large_timestamp = 10**400
    if field == "created_at":
        record["created_at"] = large_timestamp
        record["expires_at"] = large_timestamp + 1
    else:
        record["created_at"] = large_timestamp - 1
        record["expires_at"] = large_timestamp

    result = validate_approval_review(record)

    assert result[field] == large_timestamp


def test_valid_review_record_is_returned_as_detached_json_data() -> None:
    record = valid_record()

    result = validate_approval_review(record)

    assert result == record
    assert result is not record

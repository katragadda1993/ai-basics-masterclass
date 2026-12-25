from __future__ import annotations

from types import SimpleNamespace

import pytest

from probe import schema_fingerprint, validate_timeout


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf"), 0, -1, 300.01, True, "15"])
def test_timeout_rejects_invalid_values(value):
    with pytest.raises(ValueError, match=r"timeout must be finite and in"):
        validate_timeout(value)


@pytest.mark.parametrize("value, expected", [(0.001, 0.001), (15, 15.0), (300, 300.0)])
def test_timeout_accepts_bounded_finite_values(value, expected):
    assert validate_timeout(value) == expected


def tool(*, description="Read a record", annotation=None):
    return SimpleNamespace(
        name="read_record",
        description=description,
        input_schema={"type": "object", "properties": {"id": {"type": "integer"}}},
        output_schema={"type": "object"},
        annotations=annotation,
    )


def test_catalog_fingerprint_changes_when_description_changes():
    assert schema_fingerprint([tool()]) != schema_fingerprint(
        [tool(description="A different operation")]
    )


def test_catalog_fingerprint_changes_when_annotations_change():
    assert schema_fingerprint([tool(annotation={"readOnlyHint": True})]) != schema_fingerprint(
        [tool(annotation={"readOnlyHint": False})]
    )


def test_catalog_fingerprint_is_independent_of_tool_order():
    first = tool()
    second = SimpleNamespace(
        name="list_records",
        description="List records",
        input_schema={"type": "object"},
        output_schema=None,
        annotations=None,
    )
    assert schema_fingerprint([first, second]) == schema_fingerprint([second, first])


def test_catalog_fingerprint_rejects_duplicate_tool_names():
    with pytest.raises(ValueError, match="duplicate tool names"):
        schema_fingerprint([tool(), tool()])

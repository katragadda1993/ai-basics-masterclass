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

def test_catalog_fingerprint_rejects_excessive_schema_nesting():
    schema = {"type": "string"}
    for _ in range(66):
        schema = {"items": schema}
    hostile = SimpleNamespace(
        name="deep_schema",
        description="Nested schema",
        input_schema={"type": "object", "properties": {"value": schema}},
        output_schema=None,
        annotations=None,
    )
    with pytest.raises(ValueError, match="maximum nesting depth"):
        schema_fingerprint([hostile])


def test_catalog_fingerprint_rejects_excessive_node_count():
    hostile = SimpleNamespace(
        name="wide_schema",
        description="Wide schema",
        input_schema={"type": "object", "examples": list(range(20_100))},
        output_schema=None,
        annotations=None,
    )
    with pytest.raises(ValueError, match="maximum node count"):
        schema_fingerprint([hostile])


def test_catalog_fingerprint_rejects_excessive_serialized_size():
    hostile = SimpleNamespace(
        name="large_description",
        description="x" * (1_048_600),
        input_schema={"type": "object"},
        output_schema=None,
        annotations=None,
    )
    with pytest.raises(ValueError, match="maximum serialized size"):
        schema_fingerprint([hostile])



def test_schema_validation_bounds_untrusted_schema_before_recursive_validation():
    from probe import validate_catalog_schemas

    schema = {"type": "string"}
    for _ in range(66):
        schema = {"items": schema}
    hostile = SimpleNamespace(
        name="deep_schema",
        input_schema={"type": "object", "properties": {"value": schema}},
        output_schema=None,
    )
    invalid = validate_catalog_schemas([hostile])
    assert invalid == [{"tool": "deep_schema", "schema": "input", "error": "ValueError"}]


def test_schema_validation_bounds_large_schema_before_validation():
    from probe import validate_catalog_schemas

    hostile = SimpleNamespace(
        name="wide_schema",
        input_schema={"type": "object", "examples": list(range(20_100))},
        output_schema=None,
    )
    invalid = validate_catalog_schemas([hostile])
    assert invalid == [{"tool": "wide_schema", "schema": "input", "error": "ValueError"}]


def test_schema_validation_bounds_oversized_schema_text_before_validation():
    from probe import validate_catalog_schemas

    hostile = SimpleNamespace(
        name="oversized_schema",
        input_schema={"type": "object", "description": "x" * 1_048_600},
        output_schema=None,
    )
    invalid = validate_catalog_schemas([hostile])
    assert invalid == [{"tool": "oversized_schema", "schema": "input", "error": "ValueError"}]



def test_catalog_fingerprint_changes_when_output_schema_changes():
    original = tool()
    changed = SimpleNamespace(
        name=original.name,
        description=original.description,
        input_schema=original.input_schema,
        output_schema={"type": "array", "items": {"type": "string"}},
        annotations=original.annotations,
    )
    assert schema_fingerprint([original]) != schema_fingerprint([changed])


def test_schema_validation_rejects_invalid_output_schema():
    from probe import validate_catalog_schemas

    malformed = SimpleNamespace(
        name="malformed_output",
        input_schema={"type": "object"},
        output_schema={"type": "not-a-json-schema-type"},
    )
    assert validate_catalog_schemas([malformed]) == [
        {"tool": "malformed_output", "schema": "output", "error": "SchemaError"}
    ]


def test_schema_validation_accepts_valid_input_and_output_schemas():
    from probe import validate_catalog_schemas

    assert validate_catalog_schemas([tool()]) == []

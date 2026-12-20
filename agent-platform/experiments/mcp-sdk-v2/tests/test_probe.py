from __future__ import annotations

from types import SimpleNamespace

from probe import schema_fingerprint, validate_catalog_schemas


def tool(**overrides):
    fields = {
        "name": "lookup",
        "description": "Read a record",
        "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}},
        "output_schema": {"type": "object", "properties": {"value": {"type": "string"}}},
        "annotations": {"readOnlyHint": True},
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


def test_fingerprint_is_order_independent():
    assert schema_fingerprint([tool(name="z"), tool(name="a")]) == schema_fingerprint(
        [tool(name="a"), tool(name="z")]
    )


def test_description_change_invalidates_catalog():
    assert schema_fingerprint([tool()]) != schema_fingerprint(
        [tool(description="This description changed")]
    )


def test_output_schema_change_invalidates_catalog():
    assert schema_fingerprint([tool()]) != schema_fingerprint(
        [tool(output_schema={"type": "string"})]
    )


def test_annotations_change_invalidates_catalog():
    assert schema_fingerprint([tool()]) != schema_fingerprint(
        [tool(annotations={"readOnlyHint": False})]
    )


def test_unknown_objects_do_not_use_unstable_or_secret_bearing_repr():
    class Opaque:
        def __repr__(self):
            return "Bearer super-secret-token"

    assert schema_fingerprint([tool(annotations=Opaque())]) == schema_fingerprint(
        [tool(annotations=Opaque())]
    )



def test_validates_both_input_and_output_schemas():
    assert validate_catalog_schemas([tool()]) == []


def test_invalid_output_schema_is_reported_without_schema_contents():
    invalid = tool(output_schema={"type": "not-a-json-schema-type", "secret": "do-not-print"})
    result = validate_catalog_schemas([invalid])
    assert result == [{"tool": "lookup", "schema": "output", "error": "SchemaError"}]
    assert "do-not-print" not in str(result)


def test_invalid_input_schema_is_reported_with_schema_kind():
    invalid = tool(input_schema={"type": "not-a-json-schema-type"})
    assert validate_catalog_schemas([invalid]) == [
        {"tool": "lookup", "schema": "input", "error": "SchemaError"}
    ]


def test_absent_output_schema_is_supported():
    item = tool()
    del item.output_schema
    assert validate_catalog_schemas([item]) == []

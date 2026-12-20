from __future__ import annotations

from types import SimpleNamespace

import pytest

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


def test_unknown_objects_fail_closed_without_exposing_repr():
    class Opaque:
        def __repr__(self):
            return "Bearer super-secret-token"

    with pytest.raises(ValueError, match="unsupported non-JSON value") as error:
        schema_fingerprint([tool(annotations=Opaque())])
    assert "super-secret-token" not in str(error.value)


def test_explicit_model_dump_is_normalized_for_fingerprinting():
    class CatalogModel:
        def model_dump(self, *, mode, exclude_none):
            assert mode == "json"
            assert exclude_none is True
            return {"readOnlyHint": True}

    assert schema_fingerprint([tool(annotations=CatalogModel())]) == schema_fingerprint(
        [tool(annotations={"readOnlyHint": True})]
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



def test_non_finite_catalog_number_is_rejected():
    with pytest.raises(ValueError, match="non-finite"):
        schema_fingerprint([tool(annotations={"weight": float("nan")})])


def test_non_string_catalog_object_key_is_rejected():
    with pytest.raises(ValueError, match="keys must be strings"):
        schema_fingerprint([tool(annotations={1: "ambiguous"})])


def test_duplicate_tool_names_are_rejected():
    with pytest.raises(ValueError, match="duplicate tool names"):
        schema_fingerprint([tool(name="lookup"), tool(name="lookup")])


def test_empty_tool_name_is_rejected():
    with pytest.raises(ValueError, match="non-empty strings"):
        schema_fingerprint([tool(name="")])

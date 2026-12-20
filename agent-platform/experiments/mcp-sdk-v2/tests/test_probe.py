from __future__ import annotations

from types import SimpleNamespace

from probe import schema_fingerprint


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

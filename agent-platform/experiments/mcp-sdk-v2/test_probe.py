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


def test_complete_catalog_fingerprint_changes_when_resource_changes():
    from probe import catalog_fingerprint

    baseline = catalog_fingerprint(
        tools=[], resources=[{"uri": "doc://one", "name": "One"}],
        resource_templates=[], prompts=[],
    )
    changed = catalog_fingerprint(
        tools=[], resources=[{"uri": "doc://two", "name": "Two"}],
        resource_templates=[], prompts=[],
    )
    assert baseline != changed


def test_complete_catalog_fingerprint_changes_when_prompt_changes():
    from probe import catalog_fingerprint

    baseline = catalog_fingerprint(
        tools=[], resources=[], resource_templates=[],
        prompts=[{"name": "summarize", "description": "Summarize"}],
    )
    changed = catalog_fingerprint(
        tools=[], resources=[], resource_templates=[],
        prompts=[{"name": "summarize", "description": "Summarize carefully"}],
    )
    assert baseline != changed


def test_complete_catalog_fingerprint_is_order_independent():
    from probe import catalog_fingerprint

    first = catalog_fingerprint(
        tools=[], resources=[{"uri": "doc://a"}, {"uri": "doc://b"}],
        resource_templates=[], prompts=[],
    )
    second = catalog_fingerprint(
        tools=[], resources=[{"uri": "doc://b"}, {"uri": "doc://a"}],
        resource_templates=[], prompts=[],
    )
    assert first == second


def test_complete_catalog_fingerprint_rejects_oversized_resource_metadata():
    from probe import catalog_fingerprint

    with pytest.raises(ValueError, match="maximum serialized size"):
        catalog_fingerprint(
            tools=[], resources=[{"uri": "doc://large", "description": "x" * 1_048_600}],
            resource_templates=[], prompts=[],
        )


def test_complete_catalog_fingerprint_changes_when_capabilities_change():
    from probe import catalog_fingerprint

    baseline = catalog_fingerprint(
        tools=[], resources=[], resource_templates=[], prompts=[],
        capabilities=[{"tools": True, "resources": False, "prompts": False}],
    )
    changed = catalog_fingerprint(
        tools=[], resources=[], resource_templates=[], prompts=[],
        capabilities=[{"tools": True, "resources": True, "prompts": False}],
    )
    assert baseline != changed


def test_complete_catalog_fingerprint_is_stable_for_same_capabilities():
    from probe import catalog_fingerprint

    kwargs = {
        "tools": [], "resources": [], "resource_templates": [], "prompts": [],
        "capabilities": [{"tools": True, "resources": True, "prompts": True}],
    }
    assert catalog_fingerprint(**kwargs) == catalog_fingerprint(**kwargs)

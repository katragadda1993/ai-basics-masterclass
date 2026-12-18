from __future__ import annotations

import base64

import pytest

from agent_platform.mcp.header_params import (
    encode_header_value,
    extract_parameter_headers,
    header_annotations,
)


def test_nested_properties_are_extracted_and_values_encoded():
    schema = {"type": "object", "properties": {
        "scope": {"type": "object", "properties": {
            "region": {"type": "string", "x-mcp-header": "Region"},
            "enabled": {"type": "boolean", "x-mcp-header": "Enabled"},
            "limit": {"type": "integer", "x-mcp-header": "Limit"},
        }},
    }}
    headers = extract_parameter_headers(
        schema, {"scope": {"region": "東京", "enabled": False, "limit": 42}}
    )
    assert headers == {
        "Mcp-Param-Region": "=?base64?5p2x5Lqs?=",
        "Mcp-Param-Enabled": "false",
        "Mcp-Param-Limit": "42",
    }


def test_missing_and_null_parameter_values_are_omitted():
    schema = {"type": "object", "properties": {
        "region": {"type": "string", "x-mcp-header": "Region"},
    }}
    assert extract_parameter_headers(schema, {}) == {}
    assert extract_parameter_headers(schema, {"region": None}) == {}


@pytest.mark.parametrize("schema", [
    {"type": "object", "properties": {"x": {"type": "number", "x-mcp-header": "X"}}},
    {"type": "object", "properties": {"x": {"type": "string", "x-mcp-header": "bad name"}}},
    {"type": "object", "properties": {
        "x": {"type": "string", "x-mcp-header": "X"},
        "y": {"type": "string", "x-mcp-header": "x"},
    }},
    {"type": "object", "properties": {"items": {"type": "array", "items": {
        "type": "string", "x-mcp-header": "X"
    }}}},
    {"type": "object", "properties": {"choice": {"oneOf": [
        {"type": "string", "x-mcp-header": "X"}
    ]}}},
    {"type": "object", "properties": {"x": {"$ref": "#/$defs/x"}},
    "$defs": {"x": {"type": "string", "x-mcp-header": "X"}}},
])
def test_invalid_annotations_are_rejected(schema):
    with pytest.raises(ValueError):
        header_annotations(schema)


def test_runtime_types_and_safe_integer_range_are_enforced():
    string_schema = {"properties": {"x": {"type": "string", "x-mcp-header": "X"}}}
    with pytest.raises(ValueError, match="must be a string"):
        extract_parameter_headers(string_schema, {"x": 123})
    bool_schema = {"properties": {"x": {"type": "boolean", "x-mcp-header": "X"}}}
    with pytest.raises(ValueError, match="must be a boolean"):
        extract_parameter_headers(bool_schema, {"x": "false"})
    int_schema = {"properties": {"x": {"type": "integer", "x-mcp-header": "X"}}}
    with pytest.raises(ValueError, match="safe integer"):
        extract_parameter_headers(int_schema, {"x": 2**53})


def test_header_value_encoding_blocks_control_and_sentinel_collisions():
    for value in ("line1\nline2", " padded ", "=?base64?literal?="):
        encoded = encode_header_value(value)
        payload = encoded.removeprefix("=?base64?").removesuffix("?=")
        assert base64.b64decode(payload).decode("utf-8") == value
    assert encode_header_value("ordinary-value") == "ordinary-value"



def test_union_type_annotation_is_rejected_without_crashing():
    schema = {"properties": {"x": {
        "type": ["string", "null"], "x-mcp-header": "X"
    }}}
    with pytest.raises(ValueError, match="only string"):
        header_annotations(schema)

# MCP SDK v2 catalog fingerprint

The read-only SDK v2 probe fingerprints the complete tool contract that can
change model selection or dispatch behavior: tool name, description, input
schema, output schema and annotations. A change to any of these fields changes
the digest, so a cached catalog cannot silently survive a permission-hint or
output-contract change.

Catalog values are normalized from JSON-compatible values and Pydantic models.
Unknown SDK objects are rejected unless they expose an explicit `model_dump`
normalizer. Type-only placeholders are unsafe because distinct opaque values
can collapse to the same digest; `repr()` is also unsafe because it can contain
unstable addresses or credential-like data. Unsupported values fail closed with
a fixed error that does not include the object's type or representation.

Run the focused regression tests from this directory:

```bash
uv run pytest -q tests/test_probe.py
```

These tests are authored but have not been executed in the current repository
connector environment. They do not establish MCP interoperability or approval
enforcement.

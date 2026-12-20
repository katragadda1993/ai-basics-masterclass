# MCP SDK v2 catalog fingerprint

The read-only SDK v2 probe fingerprints the complete tool contract that can
change model selection or dispatch behavior: tool name, description, input
schema, output schema and annotations. A change to any of these fields changes
the digest, so a cached catalog cannot silently survive a permission-hint or
output-contract change.

Catalog values are normalized from JSON-compatible values and Pydantic models.
Unknown SDK objects are represented by their type name rather than repr(),
which can contain unstable addresses or credential-like data.

Run the focused regression tests from this directory:

```bash
uv run pytest -q tests/test_probe.py
```

These tests are authored but have not been executed in the current repository
connector environment. They do not establish MCP interoperability or approval
enforcement.

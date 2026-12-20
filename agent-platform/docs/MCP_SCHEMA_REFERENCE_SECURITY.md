# MCP schema-reference SSRF security

**Reviewed:** 2026-12-20  
**Upstream advisory:** [GHSA-rwrf-2pqf-9j8j](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-rwrf-2pqf-9j8j)  
**CVE:** CVE-2026-116686

## Upstream SDK issue

The advisory was published **2026-09-28**. MCP Python SDK versions >=1.10.0,<1.30.0 and >=2.0.0,<2.2.0 could resolve server-provided external JSON Schema references while validating tool output. The default resolver could fetch HTTP(S) URLs or read file URLs and could block the event loop without a timeout. Patched releases are v1.30.0 and v2.2.0. The production dependency is pinned to mcp==1.30.0 and the isolated v2 probe to mcp==2.4.0, both patched.

## Additional application-level boundary

The platform validates model-supplied tool arguments using jsonschema. Even with a patched SDK, our own catalog validator must not permit untrusted MCP input schemas to direct the validator to external resources.

agent_platform/mcp/catalog.py now rejects:
- $id anywhere in an untrusted input schema;
- $ref and $dynamicRef values that do not begin with a local JSON Pointer/fragment marker (#).

In-document references such as #/$defs/query remain supported. This intentionally disallows external schema composition. It is a fail-closed policy; remote schemas must be bundled or transformed by a separately reviewed, trusted configuration path rather than resolved during tool invocation.

## Regression tests

tests/test_mcp_catalog_validation.py now covers:
- HTTPS, HTTP loopback and file:// external references;
- both $ref and $dynamicRef;
- nested schema identifiers;
- valid in-document $defs references.

These tests are authored but were **not executed** in this connector-only session. The dependency floor test remains in tests/test_dependency_security_contract.py.

## Alternatives considered

1. Allow external references with a custom network resolver: rejected because it creates SSRF, file-read and timeout attack surfaces.
2. Disable all JSON Schema references: safe but unnecessarily breaks local $defs reuse.
3. Permit fragment-only references and reject external identifiers: selected; it preserves common local schema composition while preventing schema-directed I/O.

## Limitations

This control applies to tool input schemas normalized by the platform catalog. It does not replace the upstream SDK's patched output-schema validator, egress policy, transport security, or independent validation of malformed tool results. Keep MCP SDK pins at or above 1.30.0 (v1) and 2.2.0 (v2).

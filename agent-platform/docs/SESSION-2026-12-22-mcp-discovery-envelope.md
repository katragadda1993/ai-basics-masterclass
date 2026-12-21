# Session — MCP discovery envelope validation (2026-12-22)

## Shipped

The experimental MCP 2026-07-28 stateless HTTP adapter now requires
`server/discover` results to contain `resultType: "complete"`. The adapter
does not implement Multi Round-Trip Requests, so it fails closed on missing,
unknown, or `input_required` result types instead of treating them as a
successful discovery response.

Updated the discovery test fixtures to include the required result type.
Added four contract cases: three invalid/missing result-type cases and one
valid complete case.

## Changed paths

- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_stateless_http.py`
- `agent-platform/docs/MCP_STATELESS_HTTP.md`

## Design decision

Alternatives considered:
1. Ignore `resultType` and accept any response containing version metadata.
2. Treat `input_required` as complete even though MRTR is not implemented.
3. Require `complete` and reject unsupported result forms.

Choice: option 3. It avoids an ambiguous state transition and prevents callers
from negotiating or caching a discovery result that requires a follow-up round.

## Verification

- GitHub write operations: completed.
- GitHub read-back of source, tests and docs: passed; final blob SHAs recorded
  in the session output.
- Python/pytest execution: not run; this environment has no checked-out
  repository. Do not infer a passing test result from committed test code.
- No live MCP server interoperability test was run.

## Remaining risks

- Multi Round-Trip Requests remain unimplemented.
- Discovery cache semantics, OAuth, subscriptions, resources/prompts and
  registry-managed modern/legacy fallback remain incomplete.
- The adapter remains experimental; this change does not establish full MCP
  conformance or production readiness.

## Next milestone

Continue the MCP invocation authorization/approval boundary acceptance tests,
then wire stateless discovery and tool catalogs into the registry lifecycle.
Preserve the separate legacy SDK transport and require explicit protocol
selection; do not silently downgrade.

## Quality-gate result

Source and regression tests were committed and read back. Runtime test,
format, lint, type, security and smoke gates are pending local execution.
No hosted CI was added.

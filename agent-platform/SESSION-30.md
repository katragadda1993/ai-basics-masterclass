# Development session 30 — MCP HTTP endpoint hardening

A focused SSRF-prevention improvement was committed in `agent-platform/`.

- Reject link-local, multicast, unspecified and reserved IP literals even when allowlisted.
- Reject HTTPS loopback literals; preserve literal loopback HTTP for local test servers.
- Preserve explicitly allowlisted RFC1918/ULA HTTPS services for enterprise deployments.
- Add negative regression tests and update the implementation matrix.

Commits:
- Implementation: `17d7f3a9b10c24aecde1abd8b8971d0063a0c7e1`
- IPv4/IPv4-mapped IPv6 compatibility correction: `6e902596e80de641dd10bbea1b6a1a2bd7739e58`
- Tests: `abb66608fcc1c75f6def4d26940d3989b6e0fd72`
- Status: `0e1a7c78ff5e24cee0c70474f0995b90a85bb08f`
- Matrix: `pending`

Verification: GitHub write/read-back only. No local pytest, Ruff, mypy, package installation, DNS rebinding, egress, dependency/secret scan or live MCP smoke test was executed. No runtime test pass count is claimed.

Security limitation: DNS names are not resolved and pinned by the current adapter. Network egress controls and connection-time DNS/IP pinning remain necessary. This is not complete SSRF protection.

Next milestone: add a policy-enforcing HTTP client/factory with DNS resolution pinning and redirect validation, then run local HTTP and rebinding tests. MCP SDK v1 and the stateless 2026-07-28 adapter remain distinct; no interoperability claim is made.

No hosted CI added. Curriculum and `workflow-platform/` prototype unchanged. No production-readiness claim.

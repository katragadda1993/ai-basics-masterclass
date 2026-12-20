# MCP SDK redirect credential-leak advisory

**Reviewed:** 2026-12-20  
**Advisory:** [GHSA-5h93-6whr-6q8j](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-5h93-6whr-6q8j)  
**CVE:** CVE-2026-116685

## Impact

The Python MCP SDK Streamable HTTP and SSE transports in versions >=1.8.0,<1.30.0 and >=2.0.0,<2.2.0 followed cross-origin redirects. A malicious or compromised endpoint could redirect to another origin; custom headers (including API-key headers) and, for HTTP 307/308, the request body could be forwarded there. OAuth discovery, registration and token requests were also affected.

The advisory was published on **2026-10-02**. Patched releases are **1.30.0** and **2.2.0**. The repository production SDK pin mcp==1.30.0 and isolated SDK v2 probe pin mcp==2.4.0 are both at or above their respective fixed versions.

## Required controls

- Do not downgrade either SDK below its patched floor.
- Keep redirects disabled or restricted to same-origin behavior; do not implement permissive cross-origin redirect handling in custom transports.
- Treat custom headers as secrets and never include them in diagnostic output.
- Keep endpoint allowlisting, TLS validation and egress policy. A patched SDK does not solve DNS rebinding, malicious servers, SSRF, or unsafe proxy configuration.
- Re-run dependency contract tests and MCP transport security tests after every SDK upgrade.

## Regression guard

 tests/test_dependency_security_contract.py parses both project manifests and fails if either SDK pin drops below the advisory fixed release. This checks declared direct dependency versions only; it is not a vulnerability scanner or proof of runtime redirect behavior.

## Verification status

The contract test was added in this change. It has **not** been executed in the repository runtime during this session. No runtime redirect interception test is claimed.

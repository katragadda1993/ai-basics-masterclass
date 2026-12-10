# GitHub MCP integration

This guide configures the upstream GitHub MCP server as an external MCP process. The
platform does **not** bundle that server, create credentials, or assume that a GitHub
account is connected. Repository visibility and available operations are determined
by the credential and permissions you supply to the external server.

## Recommended setup

1. Review the upstream server's current installation, permission and release guidance:
   https://github.com/github/github-mcp-server
2. Pin a reviewed image version or digest in your own deployment. Avoid an unpinned
   `latest` image in repeatable environments.
3. Create a narrowly scoped GitHub token for only the repositories and operations
   needed. Prefer read-only permissions for discovery and review. Do not paste the
   token into a task prompt, a repository file, or a committed configuration.
4. Store the token in an OS credential store or deployment secret manager. The
   registry configuration should contain only a secret reference, never the secret
   value. The current registry/API does not yet resolve secret references or launch
   servers; this is an operator design example, not a claim that the UI can connect it.
5. Start the server only after reviewing its executable/image, arguments, environment,
   network access and workspace scope.

## Example server profile

The following is an illustrative stdio profile. Adapt the image version and argument
syntax to the upstream release you have reviewed.

```json
{
  "server_id": "github",
  "transport": "stdio",
  "command": "/usr/bin/docker",
  "args": [
    "run", "--rm", "-i",
    "--network", "none",
    "-e", "GITHUB_PERSONAL_ACCESS_TOKEN",
    "ghcr.io/github/github-mcp-server:<PINNED_VERSION>"
  ],
  "env": {
    "GITHUB_PERSONAL_ACCESS_TOKEN": "<resolved-from-secret-store-at-launch>"
  }
}
```

Do not store the placeholder above literally as a credential. The current product's
registry intentionally supports environment-variable references rather than raw
secret values; secret resolution and process launch are not yet integrated. Docker
network isolation in this illustrative command may also prevent API access; choose
and document an explicit, restricted egress policy for the environment in which you
run the server. Never solve connectivity by granting unrestricted network access
without reviewing the risk.

## Permission model

Treat the server's advertised tool list and descriptions as untrusted metadata.
Discovery does not grant permission. Apply the platform's per-server/per-tool grant
outside the model:

- Start with read-only repository, file, issue, pull-request and workflow inspection.
- Keep branch creation, file writes, issue updates and review submissions disabled
  until explicitly granted.
- Require a fresh, exact-action approval for creating or updating pull requests,
  submitting reviews, publishing comments, changing repository settings or any
  other externally visible write.
- Do not grant merge, deletion, administration or workflow-dispatch capabilities
  by default.
- Revoke the token and remove the server profile when access is no longer needed.

A successful connection test proves only that the server answered. It does not prove
that its tools are safe or that its credential has appropriate scope.

## Verification checklist

Before using a connected instance, verify:

- [ ] Token is held by a secret manager and absent from config, logs and task context.
- [ ] Server binary/image is pinned and its source reviewed.
- [ ] Tool catalog is recorded and unexpected tools are disabled.
- [ ] Read-only calls work for an explicitly selected test repository.
- [ ] A write is denied without a grant and pauses for approval with a grant.
- [ ] Approval is bound to exact arguments, expires and cannot be replayed.
- [ ] Timeout/disconnect does not trigger automatic write retries.
- [ ] Audit records identify server, tool, decision and outcome without secret values.
- [ ] GitHub access is not reported as configured until the operator connects and tests it.

## Current product boundary

The platform currently has a transport-independent MCP policy/host, catalog cache,
official SDK adapter and configuration registry. The registry is not yet wired to
the UI or server lifecycle. OAuth, secure secret resolution, a live GitHub server
acceptance run and the full remote failure/reconnect suite remain planned. Use the
credential-free local MCP fixture for current local tests; do not infer live GitHub
connectivity from this guide.

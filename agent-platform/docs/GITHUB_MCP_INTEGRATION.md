# GitHub MCP integration example

Status: **operator reference / experimental integration example**. This guide does not configure credentials in this repository and does not imply that the platform currently has a working GitHub MCP connection.

The official GitHub MCP Server supports repository, issue, pull-request and Actions toolsets. Its maintainers document both a hosted remote endpoint and a local container deployment. See the [official server documentation](https://github.com/github/github-mcp-server) and [GitHub setup guide](https://docs.github.com/en/copilot/how-tos/copilot-in-your-ide/customize-copilot/extend-copilot-with-tools-and-context/set-up-the-github-mcp-server).

## Remote server (OAuth-capable MCP hosts)

The documented endpoint is:

```text
https://api.githubcopilot.com/mcp/
```

Configure it in a host that implements remote MCP and GitHub OAuth. OAuth registration and token storage are host responsibilities. This product's current MCP core does **not** implement the OAuth authorization lifecycle, so do not copy a bearer token into a committed configuration file.

## Local Docker server (PAT supplied by environment)

For a host that launches stdio MCP servers, the official image can be used with a narrowly selected toolset and read-only mode:

```sh
export GITHUB_PERSONAL_ACCESS_TOKEN='use-your-secret-manager-or-shell-session'
docker run --rm -i \
  -e GITHUB_PERSONAL_ACCESS_TOKEN \
  -e GITHUB_TOOLSETS=repos,issues,pull_requests,actions \
  ghcr.io/github/github-mcp-server --read-only
```

Do not put the token literal in shell history, JSON configuration, source control, task prompts or logs. Prefer an OS secret manager or a short-lived token with only the repository permissions required. Remove the environment variable after the session if it was exported only for this process.

## Host configuration example

For MCP hosts that accept a stdio server configuration, the equivalent shape is:

```json
{
  "mcpServers": {
    "github-readonly": {
      "command": "docker",
      "args": [
        "run", "--rm", "-i",
        "-e", "GITHUB_PERSONAL_ACCESS_TOKEN",
        "-e", "GITHUB_TOOLSETS=repos,issues,pull_requests,actions",
        "ghcr.io/github/github-mcp-server",
        "--read-only"
      ],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_PERSONAL_ACCESS_TOKEN}"
      }
    }
  }
}
```

Environment interpolation syntax varies by MCP host. Verify the host's documented secret-reference mechanism before using this example; never assume the literal `${...}` form is supported.

## Security and verification

- Start read-only. GitHub's server documents that read-only mode takes precedence over individually selected write tools.
- Treat tool descriptions, repository content, issue bodies and PR comments as untrusted data.
- Do not grant write permissions merely because a tool is described as read-only.
- For write access, require a separate explicit approval in the host and use a narrowly scoped token.
- The server's available tools depend on token permissions, enabled toolsets and GitHub plan/organization policies.
- Verify discovery and a harmless read call before enabling any workflow.
- Never infer that GitHub is connected because this example exists. No credential or live GitHub MCP call is part of this repository change.

## Compatibility boundary

The platform's current MCP security core provides schema validation, operator grants, approval tickets and audit-gated invocation primitives. It does not yet provide the authenticated operator UI, OAuth lifecycle, built-in GitHub connection wizard or complete integration acceptance suite. This guide is therefore a manual reference for compatible external MCP hosts, not a claim that those missing product features are implemented.

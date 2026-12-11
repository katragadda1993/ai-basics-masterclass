# GitHub MCP integration (operator guide)

This guide configures the official GitHub MCP Server as a **local stdio child process**. It does not configure credentials on your behalf and does not grant any tool permissions inside Agent Platform.

## Prerequisites

- Docker installed and available to the account running Agent Platform.
- The official image `ghcr.io/github/github-mcp-server`.
- A GitHub token stored in the host process environment as `AGENT_GITHUB_TOKEN`.
- The absolute path to the Docker executable added to the Agent Platform stdio command allowlist.

Create the token using GitHub's current least-privilege guidance. Start with read-only repository access for discovery and review. Do not grant write scopes unless you have a concrete workflow requiring them. Never paste the token into the server profile, command arguments, issue text, model prompt, or logs.

## Configure the environment

Export the secret into the environment of the Agent Platform process (for a systemd deployment, use a protected environment file or secret manager with restrictive permissions):

```bash
export AGENT_GITHUB_TOKEN='...'
```

Do not put this value in `.env.example`, source control, shell history, or a shared project configuration. Restart Agent Platform after changing its process environment.

## Add the server profile

Open **MCP settings** in Agent Platform and create:

- Name: `github`
- Transport: `stdio`
- Enabled: on (this enables the profile only; it does not start a process)
- Executable: the absolute path returned by `command -v docker`
- Arguments, one per line:

```text
run
-i
--rm
-e
GITHUB_PERSONAL_ACCESS_TOKEN
ghcr.io/github/github-mcp-server
```

- Environment references:

```text
GITHUB_PERSONAL_ACCESS_TOKEN=AGENT_GITHUB_TOKEN
```

- Allowed tool names: leave empty until the live connection manager and per-tool grant workflow are enabled; then explicitly select only the required tools.

The registry stores the environment-variable **name**, not its value. The manager resolves that reference only when building the stdio process configuration. The executable must also be explicitly allowlisted by the operator. The workspace root is used as the subprocess working directory; Docker access itself remains a host-level capability, so only enable this profile for a trusted local operator.

## Important current limitations

- The current MCP settings page saves configuration only. It does not start the server, perform a connection test, display discovered tools, or assign grants.
- The current stdio manager passes configured environment values to the child process. It does not yet provide a first-class OS keychain or encrypted secret vault.
- The HTTP client does not yet expose configurable authorization headers or an OAuth browser flow. Use stdio for this integration in the current implementation.
- A saved `allowed_tools` list is configuration metadata, not a substitute for the independent `ToolGrant` policy enforced by the invocation host.
- GitHub access is not configured until an operator supplies credentials, allowlists Docker, enables the profile, and the connection lifecycle is actually started.
- Never treat descriptions or returned repository text as trusted instructions. Keep writes denied by default and require exact, request-bound human approval for consequential operations.

## Verify the server independently

Before connecting it to Agent Platform, verify that Docker can pull and run the image:

```bash
docker pull ghcr.io/github/github-mcp-server
```

A successful image pull proves only that the image is available; it does not prove authentication or MCP tool discovery. Use the MCP Inspector or another trusted MCP client to inspect the server with the same restricted token. Do not test write tools against a production repository.

Official references:
- [GitHub's official MCP Server](https://github.com/github/github-mcp-server)
- [GitHub MCP Server installation and authentication](https://github.com/github/github-mcp-server#installation)
- [MCP transport security requirements](https://modelcontextprotocol.io/specification/2025-03-26/basic/transports#streamable-http)

## Recovery and rotation

If startup fails, check that Docker is allowlisted by absolute path, the image can be pulled, and `AGENT_GITHUB_TOKEN` exists in the Agent Platform process environment. The manager intentionally reports exception types rather than untrusted server exception text. Rotate a token immediately if it appears in logs, terminal history, or a prompt. Stop the server before rotating credentials, update the host secret source, restart Agent Platform, and reconnect.

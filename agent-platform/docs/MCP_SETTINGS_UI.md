# MCP settings page

Open `http://127.0.0.1:8000/mcp` while the local application is running.

The page currently manages declarative profiles through the loopback-only
`/v1/mcp/servers` API:

- Add/update stdio or Streamable HTTP profile metadata.
- Set an enabled flag for configuration intent.
- Record environment-variable *references*, never secret values.
- Record an explicit list of allowed tool names as configuration metadata.
- Remove a profile.

## Deliberate limitations

This page is not a connection manager. Saving or enabling a profile does not
launch a process, connect to a remote endpoint, resolve an environment reference,
discover tools, or create an effective permission grant. The displayed allowed
tool list is inert until a separately reviewed runtime grant manager is connected.
A successful save response reports `connected: false` and
`permissions_changed: false`.

The UI does not accept credential values. For example, enter
`SERVICE_TOKEN=AGENT_SERVICE_TOKEN`, then provision `AGENT_SERVICE_TOKEN`
outside the application in the process environment or a future OS secret store.
Do not put the secret value in this form.

The management API requires a loopback TCP peer and, for browser requests, a
plain-HTTP loopback Origin whose full authority (including port) matches Host.
Keep the service bound to localhost. These checks are not authentication and
must not be bypassed by a reverse proxy.

## Suggested local profile

For a local test process, use an absolute executable path and explicit arguments.
The eventual lifecycle manager must independently enforce executable allowlists,
workspace scope, environment filtering, timeouts and per-tool grants before launch.

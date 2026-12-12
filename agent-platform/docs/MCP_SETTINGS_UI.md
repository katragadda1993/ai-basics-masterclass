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


## Live lifecycle controls

The settings page now also reads `GET /v1/mcp/lifecycle/status` and offers
operator-triggered Start and Stop controls for each configured profile, plus
Refresh and Reconcile enabled profiles. These operations call the application's
lifespan-owned manager. Start remains disabled for profiles whose configuration
is disabled. Reconcile is explicit; saving a profile never starts it.

Before starting a profile, configure the exact executable path in
`APP_MCP_ALLOWED_COMMANDS` or exact HTTPS hostname in
`APP_MCP_ALLOWED_HTTP_HOSTS`. Empty allowlists deny startup. A successful
connection only discovers server capabilities; it does not grant model access
to tools. Tool-level effective grant management and invocation approval remain
separate unfinished work. Stop a connection before removing its profile.

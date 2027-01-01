# MCP catalog lifecycle and approval invalidation

## Invariant

A cached MCP tool catalog is usable only while its server is connected and its
capabilities have been discovered successfully for the current connection.
Disconnecting or disabling a server replaces its cached catalog with an empty
catalog. A failed connection or tool-discovery attempt also clears the previous
catalog rather than leaving stale tools available to task selection or approval
preparation.

The empty replacement advances the catalog generation. Since approval tickets
are bound to the catalog policy fingerprint, tickets issued against the previous
tool schema, description, annotation, or operator risk classification cannot be
reused after rediscovery.

## Recovery

1. The registry closes the prior transport.
2. The cached catalog is invalidated.
3. A new transport is created and protocol negotiation runs.
4. Tool discovery validates the new catalog.
5. Only successful discovery repopulates the cache.

A discovery failure leaves the server failed and the catalog empty. Reconnect
does not replay tool calls. The caller must re-prepare and re-approve any write
against the newly discovered catalog.

## Security notes

- MCP descriptions and annotations remain untrusted.
- Operator risk labels are included in the catalog fingerprint.
- Empty catalog replacement is an invalidation operation, not a grant.
- A server being connected does not grant access; invocation still requires
  operator authentication, an exact tool grant, schema validation, and (for
  writes) a fresh single-use approval ticket.
- The registry and catalog are currently in-process components. Multi-worker
  deployments must share the configured durable catalog state and use the same
  deployment epoch; deployment wiring and cross-worker lifecycle supervision
  remain operator responsibilities.

## Verification

Run:

```bash
pytest -q tests/test_mcp_catalog_lifecycle.py tests/test_mcp_registry.py
```

The lifecycle regression tests cover disconnect/reconnect, failed discovery,
and disable. They are committed but must be run in a local checkout; the
GitHub repository connector cannot execute this Python test suite.

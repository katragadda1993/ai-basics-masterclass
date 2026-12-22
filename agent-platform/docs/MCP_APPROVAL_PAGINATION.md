# MCP approval inbox pagination

The operator-scoped approval inbox uses keyset pagination. Call
`SQLiteApprovalStore.list_pending(operator_id, limit=100)` for the first page.
For the next page, pass the final row's `expires` and `ticket` as
`after_expires` and `after_ticket`.

Both cursor fields are mandatory together. The timestamp must be finite and
the ticket must be non-empty. Page size is an integer from 1 through 500.
Ordering is `expires ASC, id ASC`; the unique ticket tie-breaker makes the
cursor deterministic when multiple approvals share an expiry time. SQLite
creates `idx_approvals_inbox(operator_id, state, expires, id)` after additive
column migrations so existing databases receive the same access path. This
matches the equality filters followed by the expiry range/order and cursor key.

The SQL query continues to enforce operator identity, pending state and
non-expired state before returning rows. Arguments and argument hashes are
never included in the projection. This store method is not an HTTP authorization
endpoint: an eventual API must derive operator identity from its authenticated
session, apply CSRF protection to browser mutations, and keep ticket IDs out
of model context and model-visible logs.

Example:

```python
page = store.list_pending(operator_id, limit=50)
if page:
    last = page[-1]
    next_page = store.list_pending(
        operator_id, limit=50,
        after_expires=last["expires"],
        after_ticket=last["ticket"],
    )
```

This pagination contract is covered by authored regression tests. Runtime
execution remains pending until the repository is checked out in a Python
environment.

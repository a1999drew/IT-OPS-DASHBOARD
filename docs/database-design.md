# Database Design

All tables are defined as SQLAlchemy models in `backend/app/models.py`.
Types are kept portable across SQLite (zero-config dev) and PostgreSQL
(docker-compose) - no Postgres-only column types, so the schema below is
identical on both.

## Entity overview

| Table              | Purpose                                            | Key relationships |
|---------------------|-----------------------------------------------------|--------------------|
| `roles`             | The four RBAC roles (admin/technician/manager/employee) | ↔ `permissions` (many-to-many via `role_permissions`); ← `users` |
| `permissions`        | Granular permission codes (`ticket:delete`, `asset:create`, ...) | ↔ `roles` |
| `role_permissions`   | Join table for the roles↔permissions many-to-many | - |
| `users`              | Accounts; every user has exactly one role         | → `roles`; ← `tickets`, `comments`, `notifications` |
| `tickets`            | Helpdesk tickets - the flagship module            | → `users` (requester, assignee), → `assets`; ← `comments` |
| `comments`           | Ticket conversation thread                        | → `tickets`, → `users` |
| `assets`             | Inventory items, each with a generated `asset_tag` | ← `tickets`, ← `devices` (1:1) |
| `devices`            | Monitored hosts; optionally linked to an asset    | → `assets` (1:1); ← `alerts` |
| `alerts`             | Raised by heartbeat threshold breaches or log analysis | → `devices` (nullable - log-analysis alerts aren't device-specific) |
| `backups`            | One row per backup run (manual or nightly)        | - |
| `reports`            | Frozen JSON snapshots: KPI, backup-summary, log-analysis | - |
| `notifications`      | Per-user inbox items                              | → `users` |
| `audit_logs`         | Every CREATE/UPDATE/DELETE/LOGIN across the API   | → `users` (nullable) |

## Design notes

**RBAC is fully normalized**, not just an enum on `users`. `roles` and
`permissions` are independent tables joined through `role_permissions`,
so a permission can belong to multiple roles and a role can hold many
permissions - the shape you'd want if a fifth role or a new fine-grained
permission shows up later. Route guards in practice check `role.name`
(`require_roles("admin", "technician")`, simple and readable in a
function signature), while `require_permission("ticket:delete")` is also
available and checks the `permissions` table directly - both are wired
against the same seeded data (`app/seed.py`), and `GET /api/users/roles`
exposes the live role→permission matrix for the Admin UI.

**Indexes** are on every column that a filter or lookup actually hits:
`tickets.status`, `tickets.priority`, `tickets.category`,
`tickets.created_at` (list filters + sort), `users.email` (login),
`assets.asset_tag` (QR code resolution), `devices.status`, `alerts.severity`
/`alerts.acknowledged`, `audit_logs.entity`/`action`/`created_at`. Nothing
is indexed speculatively - each one maps to a real query in a router.

**Ticket ↔ Asset is optional.** A ticket can reference the asset it's
about (`tickets.asset_id`), but doesn't have to - most helpdesk tickets
aren't tied to a specific piece of hardware.

**Device ↔ Asset is one-to-one and optional.** Not every monitored host
is a tracked asset (e.g. a router might be monitored before it's ever
entered into inventory), and not every asset is a monitored host (e.g. a
printer).

**Soft delete isn't used.** Deleting a user is a `PATCH .../deactivate`
(sets `is_active = False`, preserves history everywhere they're
referenced); deleting a ticket or asset is a real `DELETE` restricted to
admins, since those genuinely can be removed without breaking referential
meaning elsewhere. This distinction is deliberate, not an oversight.

## Migration path

The current setup calls `Base.metadata.create_all()` at startup, which is
fine for a project at this stage but doesn't version schema changes. The
natural next step is Alembic: `alembic init`, autogenerate an initial
revision from the current models, and switch the startup hook in
`app/main.py` to `alembic upgrade head` instead. Deliberately left out
of this pass to keep the delivered scope honest about what's tested
versus what's scaffolding - see the README's Roadmap section.

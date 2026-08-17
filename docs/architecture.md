# Architecture

## Overview

```
┌─────────────┐      HTTPS       ┌──────────────────┐
│   Browser   │ ───────────────► │  nginx (frontend) │
└─────────────┘                  │  static React app │
                                  │  + /api reverse    │
                                  │    proxy           │
                                  └─────────┬──────────┘
                                            │ /api/*
                                            ▼
                                  ┌──────────────────┐
                                  │  FastAPI backend  │──────► /metrics (Prometheus)
                                  │  (uvicorn)         │
                                  └───┬──────────┬─────┘
                                      │          │
                         SQLAlchemy   │          │  enqueue
                                      ▼          ▼
                              ┌────────────┐  ┌────────┐      ┌────────────────┐
                              │ PostgreSQL │  │ Redis  │◄────►│ celery-worker   │
                              └────────────┘  │(broker)│      │ celery-beat     │
                                              └────────┘      │ (nightly backup)│
                                                               └────────────────┘
```

Everything left of the arrow into Postgres/Redis also works with **zero
containers at all**: run the backend directly with `uvicorn`, and by
default it uses a local SQLite file and runs Celery tasks "eagerly"
(synchronously, in-process). Docker Compose swaps in the "real"
infrastructure without touching a single line of application code -
`app/config.py` is the only place that knows the difference, and it's
driven entirely by environment variables.

## Why that design

**One codebase, two runtime shapes.** A grader or interviewer should be
able to clone the repo and run the whole thing with `pip install` + `npm
install`, no Docker required, in under a minute. The same code should
also demonstrate the "real" production shape (Postgres, Redis-backed
Celery, nginx, Prometheus) without a fork or a config rewrite. Achieving
both meant every infrastructure dependency needed a safe local default:
`DATABASE_URL` defaults to a SQLite file; `CELERY_BROKER_URL` defaults to
an in-memory broker with `task_always_eager=True`. Both are overridden by
`docker-compose.yml`, not by different code.

**RBAC as data, not `if` statements.** `roles`, `permissions`, and the
`role_permissions` join table are real rows, seeded in `app/seed.py` and
readable via `GET /api/users/roles`. Route protection uses a small
dependency factory (`require_roles("admin", "technician")`) rather than
hand-rolled checks scattered through every handler, so the RBAC boundary
for a given endpoint is visible in its function signature.

**The AI assistant is provider-agnostic on purpose.** `app/ai_provider.py`
exposes one function, `summarize_ticket()`, with two implementations
behind it: a dependency-free local heuristic (extractive summarization +
keyword-matched fix suggestions) that runs with no setup, and a real
Anthropic API call that activates the moment `ANTHROPIC_API_KEY` is set.
Callers never know which one ran. This is the shape any "swap the AI
vendor later" requirement actually takes in production.

**nginx does double duty.** Rather than a dedicated reverse-proxy
container in front of two upstream services, the frontend's own nginx
serves the built React bundle *and* proxies `/api/*` to the backend
container. One fewer moving part, and the frontend never needs to know
its own backend's hostname - in dev, Vite's proxy (`vite.config.js`)
plays the same role, so the app's own code always calls same-origin
`/api/...` regardless of environment.

## Request lifecycle (ticket status change, as an example)

1. Browser: `PATCH /api/tickets/42 {"status": "resolved"}` with a JWT in
   the `Authorization` header.
2. nginx (or Vite's dev proxy) forwards `/api/*` to the backend untouched.
3. FastAPI's `OAuth2PasswordBearer` extracts the token; `get_current_user`
   decodes it and loads the `User` row (`app/deps.py`).
4. `require_roles(...)`-guarded routers check the caller's role before
   the handler body runs at all.
5. The handler mutates the row via SQLAlchemy, commits, then calls
   `record_audit()` (writes an `AuditLog` row) and `notify()` (writes a
   `Notification` row for the ticket's requester) - see `app/audit.py`.
6. The response is the updated `TicketOut` schema; Prometheus's
   instrumentator records the request's latency/status under the hood.

## What would change for a "real" production deployment

- **Migrations.** `Base.metadata.create_all()` runs at startup for
  convenience; a real deployment would use Alembic so schema changes are
  versioned and reversible instead of inferred from the current models.
- **Secrets.** `SECRET_KEY` and the seeded demo passwords are placeholders
  clearly marked as dev-only; a real deployment injects these via a
  secrets manager, never a committed `.env`.
- **The heartbeat endpoint** (`POST /api/devices/{id}/heartbeat`) is
  intentionally unauthenticated (a monitoring agent, not a human, calls
  it) - production would protect it with a per-device API key rather than
  leaving it open.
- **Horizontal scaling.** `uvicorn` runs a single process here; behind a
  real load balancer you'd run multiple backend replicas (the app is
  already stateless - JWTs, no server-side sessions - so this is a
  docker-compose/orchestrator change, not a code change).

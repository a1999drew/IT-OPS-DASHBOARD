# IT Operations Dashboard

A unified IT helpdesk, infrastructure monitoring, asset management,
backup, log-analytics, reporting, and AI-assisted support platform.
Built as a full-stack portfolio project: FastAPI + PostgreSQL backend,
React frontend, Celery/Redis background jobs, Docker Compose deployment,
Prometheus/Grafana observability.

Every module below is a real, tested, working implementation - not a
mockup. See [What's actually implemented](#whats-actually-implemented)
for an honest breakdown of what's fully built versus scaffolded for
later, and [docs/interview-notes.md](docs/interview-notes.md) for the
real bugs and decisions behind it.

## Quick start (Docker Compose - recommended)

```bash
git clone <this-repo>
cd itops-dashboard
docker compose up --build
```

That's it - no `.env` file required (every setting has a working
default; copy `.env.example` to `.env` first only if you want to
override something). Then open:

| Service | URL |
|---|---|
| Dashboard | http://localhost |
| API docs (Swagger) | http://localhost:8000/docs |
| Grafana | http://localhost:3000 (anonymous viewer access enabled) |
| Prometheus | http://localhost:9090 |

Log in with any of the seeded demo accounts (password for all:
`ChangeMe123!`):

| Role | Email |
|---|---|
| Admin | admin@itops-dashboard.com |
| Technician | tech@itops-dashboard.com |
| Manager | manager@itops-dashboard.com |
| Employee | employee@itops-dashboard.com |

## Quick start (no Docker)

**Backend** (defaults to a local SQLite file, no setup needed):
```bash
cd backend
python -m pip install --upgrade pip setuptools wheel
python -m app.seed        # roles, demo accounts, sample data
uvicorn app.main:app --reload
```

**Frontend**, in a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

## Running the tests

```bash
# Backend: 21 tests covering RBAC, ticket lifecycle, assets, monitoring, AI
cd backend && pytest -v

# Frontend E2E: 10 Playwright tests driving a real headless browser
cd frontend
npm install
npx playwright install chromium   # one-time browser download
# in one terminal: a seeded backend must be running on :8000 (see above)
npm run e2e
```
Both suites also run in CI on every push - see `.github/workflows/ci.yml`.

## What this is

Seven modules sharing one auth system and one RBAC model:

- **Helpdesk** - tickets with status/priority/category, threaded
  comments, assignment, and full audit history
- **Asset Inventory** - hardware records with auto-generated tags and
  printable QR codes that resolve back to the asset
- **Infrastructure Monitoring** - device health (CPU/memory/disk),
  heartbeat ingestion, automatic alerting on threshold breaches
- **Backups** - on-demand and nightly-scheduled (Celery beat), verified
  and checksummed, with full history
- **Log Analytics** - upload a log file, get CRITICAL/ERROR/WARNING
  counts and a generated report, auto-escalated to an alert if serious
- **Reporting** - live KPI dashboard (resolution time, device uptime,
  backup success rate) plus frozen point-in-time snapshots
- **AI Assistant** - ticket summarization and suggested fixes; works
  out of the box with no API key, upgrades to the real Claude API the
  moment you set one

Four roles - **admin, technician, manager, employee** - gate every
endpoint via a real `roles`/`permissions` RBAC schema, not a hardcoded
enum. See [docs/database-design.md](docs/database-design.md).

## What's actually implemented

Everything in the module list above is real: working endpoints, a real
database schema, a real (tested) React UI, and either pytest or
Playwright coverage. Specifically verified while building this (not just
written and assumed to work):

- 21/21 backend pytest tests passing
- 10/10 Playwright E2E tests passing through a real headless browser
- The full stack run once against zero-config SQLite + in-process Celery,
  and once against real PostgreSQL + real Redis + a real Celery worker
  process, confirming both deployment shapes actually work
- The `/metrics` endpoint verified to produce real Prometheus exposition
  output

**Deliberately scaffolded, not fully built** (called out here rather than
silently left incomplete):
- **Migrations**: schema is created via `Base.metadata.create_all()`, not
  Alembic. Fine for this stage; see `docs/database-design.md` for the
  upgrade path.
- **PDF export of reports**: the log-analysis and KPI reports are fully
  functional and return structured JSON; rendering that JSON as a
  downloadable PDF is not yet built.
- **Cloud deployment** (Azure/AWS, Terraform, live CI/CD to a real
  cluster): the GitHub Actions workflow runs tests and builds on every
  push; it does not deploy anywhere, since that requires cloud
  credentials this repo can't ship with.
- **SSO, mobile app, real-time WebSocket updates**: listed in the
  Roadmap below - not started.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Database | PostgreSQL 16 (prod), SQLite (zero-config dev) |
| Background jobs | Celery + Redis (nightly backups, log analysis) |
| Auth | JWT (python-jose) + bcrypt (passlib) |
| Frontend | React 18, React Router, Vite, plain CSS (no framework) |
| AI | Local heuristic summarizer, or the real Anthropic API if configured |
| Testing | pytest (backend), Playwright (E2E) |
| Infra | Docker Compose, nginx, Prometheus, Grafana |
| CI | GitHub Actions |

## Project structure

```
itops-dashboard/
├── backend/
│   ├── app/
│   │   ├── routers/          # one file per module (tickets, assets, ...)
│   │   ├── models.py          # SQLAlchemy schema
│   │   ├── schemas.py         # Pydantic request/response models
│   │   ├── seed.py            # roles, demo accounts, sample data
│   │   ├── ai_provider.py     # pluggable local/Anthropic summarizer
│   │   └── tasks.py           # Celery: nightly backup, log analysis
│   ├── tests/                 # pytest suite
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/              # one file per route
│   │   ├── components/         # Layout, Modal, StatusBadge, ...
│   │   └── api/                 # axios client + auth context
│   ├── e2e/                    # Playwright suite
│   └── Dockerfile
├── docker/                     # nginx.conf, prometheus.yml, grafana provisioning
├── docs/                       # architecture, DB design, API reference, interview notes
├── .github/workflows/ci.yml
└── docker-compose.yml
```

## Roadmap

Carried over from the original project brief, roughly in priority order:
- Alembic migrations
- PDF rendering for generated reports
- Real-time updates (WebSocket or SSE) instead of manual refresh
- SSO (SAML/OIDC) for enterprise login
- Mobile companion app
- Terraform + actual cloud deployment (Azure or AWS) wired into CI/CD
- Per-device API keys for the monitoring heartbeat endpoint

## License

MIT - see [LICENSE](LICENSE).

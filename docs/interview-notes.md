# Interview Talking Points

Concrete things that actually happened while building this, organized by
the kind of question they answer. Specifics beat platitudes - each of
these has a "why," not just a "what."

## "Tell me about a design decision you're proud of"

**The zero-config/production dual path.** Every infrastructure dependency
(database, task broker) has a safe local default in `app/config.py` -
SQLite, and Celery in eager/synchronous mode - overridden entirely by
environment variables in `docker-compose.yml`. Same code, two runtime
shapes, no `if ENVIRONMENT == "docker"` branching anywhere. This is the
pattern that lets a project be both instantly runnable for a reviewer and
representative of "real" infra for a production conversation.

**RBAC as data.** `roles`/`permissions`/`role_permissions` are real,
seeded, queryable tables (`GET /api/users/roles` exposes the live
matrix) rather than a hardcoded enum with scattered `if role ==
"admin"` checks. Adding a fifth role or a new fine-grained permission is
a data change, not a code change.

## "Walk me through a bug you found and fixed"

While seeding demo data, the KPI endpoint's average-resolution-time came
back as **exactly -1.0 hours** - a ticket can't take negative time to
resolve. The seed script set a resolved ticket's `resolved_at` to "2
hours ago" but left `created_at` at its default (effectively "now"),
so `resolved_at` landed *before* `created_at`. Fixed by explicitly
backdating `created_at` to a day earlier in the seed data. The deeper
fix was adding a second one while I was in there: the KPI calculation
used `if avg_resolution_hours else None`, which would have silently
turned a genuine 0-hour average into `None` (falsy-zero bug) - changed
to an explicit `is not None` check. Neither would have been caught by
reading the code in isolation; both showed up because the API was
actually exercised end-to-end with real data, not just unit-tested with
convenient numbers.

## "How do you approach testing?"

Three layers, each catching a different class of bug:
- **21 pytest tests** (backend) - RBAC boundaries per role, ticket
  lifecycle, asset management, monitoring thresholds, AI endpoint
  gating. Run against an isolated SQLite file rebuilt fresh per test.
- **10 Playwright E2E tests** (frontend, `frontend/e2e/smoke.spec.js`) -
  a real headless browser driving the actual UI: login, every page
  render, the full create-ticket → assign → comment → AI-summarize flow,
  and confirming an employee is redirected away from `/admin` rather
  than just trusting the nav hides the link.
- **Manual verification against real infrastructure** - beyond the test
  suites, the backend was run once against SQLite with Celery in eager
  mode, and once against actual Postgres 16 + Redis + a live Celery
  worker process, to confirm the "production" code path (not just the
  convenient dev path) actually works - including watching a backup task
  get picked up asynchronously by a separate worker process rather than
  running in-process.

## "How would this scale / what would you change for production?"

See `docs/architecture.md`'s "What would change for a real production
deployment" section verbatim - Alembic migrations instead of
`create_all()`, a secrets manager instead of `.env`, a per-device API
key on the heartbeat endpoint instead of leaving it open, and multiple
stateless backend replicas behind the existing nginx/load balancer
(the app already holds no server-side session state - it's JWT-only -
so horizontal scaling is an orchestration change, not a rewrite).

## "Tell me about a tradeoff you made under time constraints"

The AI Assistant's "suggested fix" feature uses a local keyword-matched
knowledge base by default rather than always calling an LLM - a
deliberate choice so the feature works with zero API cost and zero
external dependency out of the box, while `app/ai_provider.py` still
defines a real, working path to the Claude API for anyone who sets
`ANTHROPIC_API_KEY`. Similarly, the log-analysis workflow produces a
structured JSON report (counts + sample lines by severity) rather than a
rendered PDF - the analysis itself is real and complete; PDF rendering
of an already-structured report is a presentation layer, not the hard
part, and is called out explicitly in the roadmap rather than silently
left out.

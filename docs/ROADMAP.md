# ROADMAP — Diarra

The ordered task list. Work top to bottom. One task per commit. Tick the box only when
every acceptance criterion holds and `make check` is green.

Estimates assume full-time work. If a task takes more than twice its estimate, stop and
reconsider the approach rather than pushing through.

---

## Week 1 — Backend foundations

### T1 · Repository skeleton and tooling — 3h
- [ ] `backend/pyproject.toml` with FastAPI, SQLAlchemy 2.0, asyncpg, Alembic, Pydantic v2, arq, structlog, pytest, ruff, mypy
- [ ] `Makefile` with `up`, `install`, `test`, `lint`, `types`, `check`
- [ ] `docker-compose.yml` for Postgres 16 and Redis 7
- [ ] `.env.example` and `core/config.py` loading settings with Pydantic Settings
- [ ] `.github/workflows/ci.yml` running lint, types and unit tests

**Done when:** `make up && make install && make check` succeeds on a clean clone.

### T2 · Domain: money and rounding — 3h
- [ ] `domain/money.py`: `Money` value object over integer minor units, currency-aware
- [ ] Line total computation: quantity (thousandths) × unit price, banker's rounding, then tax at basis points
- [ ] Hypothesis property tests for associativity, no negative totals, rounding stability

**Done when:** invariants I1, I2 and I9 have named passing tests.

### T3 · Database models and first migration — 4h
- [ ] SQLAlchemy models for every entity in SPEC section 3, UUID v7 keys, UTC timestamps
- [ ] Unique constraints: `(org_id, user_id)`, `(org_id, number)`, `(template_id, period_key)`, `users.email`
- [ ] Indexes on `(org_id, status, due_date)` and `(org_id, customer_id)`
- [ ] Alembic revision with a working `downgrade()`
- [ ] testcontainers fixture in `tests/integration/conftest.py`

**Done when:** `make migrate` applies and rolls back cleanly against a fresh database.

### T4 · Auth: register, login, refresh — 5h
- [ ] Argon2id password hashing
- [ ] Access JWT (15 min) and rotating refresh tokens stored hashed
- [ ] `POST /auth/register` creating a user plus their first organisation as `owner`
- [ ] `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me`
- [ ] `get_current_user` dependency; RFC 9457 error handler wired app-wide

**Done when:** the full auth cycle is covered including expired token, reused refresh token and wrong password.

### T5 · Organisations, memberships, role enforcement — 4h
- [ ] `require_role(org_id, minimum)` dependency resolving membership from the token subject
- [ ] Org creation, member invite, role change
- [ ] Cross-tenant access returns 404, not 403

**Done when:** a test proves a member of org A receives 404 for every resource of org B.

### T6 · Customers CRUD — 3h
- [ ] List with cursor pagination and search, create, update, archive
- [ ] Role enforcement per the SPEC permission matrix

**Done when:** every endpoint has a success test and an authorisation-failure test.

### T7 · Invoices: draft lifecycle — 6h
- [ ] Create draft with line items, recompute totals server-side, never trust client totals
- [ ] Update draft, list with filters (`status`, `customer_id`, `due_before`, `due_after`, `q`)
- [ ] Get one with line items
- [ ] Status derivation implemented in `domain/invoice.py` and unit-tested against the SPEC table

**Done when:** invariant I5 has a passing table-driven test covering all seven rows.

### T8 · Gapless numbering and send — 5h
- [ ] Per-org counter row, `SELECT … FOR UPDATE`, allocation inside the send transaction
- [ ] `POST /invoices/{id}/send` — idempotent, allocates the number, sets `sent_at`
- [ ] `POST /invoices/{id}/void` — refused when `amount_paid > 0`
- [ ] Concurrency test: 20 parallel sends produce exactly the numbers 1..20, no gaps, no duplicates

**Done when:** invariant I3 passes and the test is genuinely concurrent, not sequential.

---

## Week 2 — Payments, background work, web UI

### T9 · Payments with idempotency — 5h
- [ ] `POST /invoices/{id}/payments` requiring `Idempotency-Key`
- [ ] Key, request digest and response persisted; replay returns the stored response
- [ ] Overpayment rejected with 409; payment on draft or void rejected with 409
- [ ] `amount_paid` maintained in the same transaction as the payment insert

**Done when:** invariants I4, I6 and I7 pass, plus a concurrent double-submit test that produces exactly one payment.

### T10 · Reports — 4h
- [ ] `GET /reports/cashflow` — invoiced, collected and outstanding per period
- [ ] `GET /reports/aging` — buckets 0–30 / 31–60 / 61–90 / 90+
- [ ] Single-query implementations; assert the query count in the test

**Done when:** both endpoints return correct figures on a seeded fixture and each issues at most two queries.

### T11 · Background worker — 4h
- [ ] arq worker wired to Redis
- [ ] Nightly overdue sweep refreshing derived status
- [ ] Recurring invoice generation, idempotent on `(template_id, period_key)`
- [ ] Test that running generation twice for the same period creates one invoice

**Done when:** invariant I8 passes and the worker starts under `make dev`.

### T12 · Attachments — 3h
- [ ] Multipart upload, content-type allowlist, 10 MB cap, random storage key
- [ ] Local filesystem in development behind an interface that an S3 implementation can replace

**Done when:** oversize and disallowed content types are both rejected with 422.

### T13 · Web: shell and auth — 5h
- [ ] Next.js 15 App Router, TypeScript strict, Tailwind, shadcn/ui
- [ ] Login and register pages, token storage, refresh on 401
- [ ] App shell with organisation switcher
- [ ] Zod schemas in `web/src/lib/schemas.ts` mirroring the API

**Done when:** a user can register, log in and see an empty dashboard.

### T14 · Web: invoices and customers — 7h
- [ ] Invoice list with filters, pagination and status badges
- [ ] Invoice detail with line items and payment history
- [ ] Create and edit draft, send, void
- [ ] Customer list and form
- [ ] TanStack Query with optimistic updates on send

**Done when:** the full invoice lifecycle is operable from the browser.

### T15 · Web: dashboard and reports — 4h
- [ ] Cash-flow chart and aging table
- [ ] Record-payment dialog
- [ ] Empty and error states everywhere — no blank screens

**Done when:** Playwright covers create-and-send, record-payment and read-aging.

### T16 · Deploy — 4h
- [ ] Multi-stage Dockerfiles for backend and web
- [ ] Fly.io (or Render) deployment, managed Postgres and Redis
- [ ] Migrations as a release command
- [ ] `/healthz` and `/readyz`
- [ ] CI deploys green `main` automatically

**Done when:** a public URL serves the app and a demo account works.

---

## Week 3 — MCP, observability, the story

### T17 · MCP server skeleton — 5h
- [ ] Official Python MCP SDK, Streamable HTTP transport
- [ ] Mounted as a separate ASGI app sharing the service layer
- [ ] `search_invoices` and `get_invoice`, compact paginated results
- [ ] Verified working in MCP Inspector

**Done when:** an MCP client lists both tools and receives correct data.

### T18 · MCP authorization — 6h
- [ ] OAuth 2.1 resource server: Protected Resource Metadata endpoint, audience validation
- [ ] Scopes `invoices:read` and `invoices:write`
- [ ] Missing scope returns 401; insufficient scope returns 403 with the precise `WWW-Authenticate` challenge
- [ ] A token issued for another audience is rejected

**Done when:** integration tests cover baseline access, the scope challenge and the step-up retry.

### T19 · Remaining tools and elicitation — 5h
- [ ] `cashflow_summary`, `list_overdue_customers`
- [ ] `record_payment` requiring elicitation confirmation before mutating
- [ ] Refusal with a clear explanation when the client lacks elicitation support
- [ ] Every tool call writes an `AuditEvent` naming the resolved principal

**Done when:** a test drives the elicitation confirm path and the decline path.

### T20 · Observability — 4h
- [ ] OpenTelemetry spans across API, services, database and MCP tools
- [ ] structlog JSON logs carrying `request_id` and `org_id`
- [ ] Prometheus metrics and a Grafana dashboard JSON committed to the repo

**Done when:** one trace shows an MCP tool call through to the SQL statement.

### T21 · Load test and one optimisation — 5h
- [ ] k6 script in `scripts/load/`
- [ ] Seed script producing 1,000 invoices and 3,000 payments
- [ ] Measure p99 for the invoice list and the cash-flow report
- [ ] Find the slowest path, profile with py-spy, fix one bottleneck, re-measure
- [ ] Record both numbers and the flame graph

**Done when:** the README carries a before-and-after with the commit that changed it.

### T22 · ADRs and runbook — 3h
- [ ] ADR 0001 money as integers · 0002 modular monolith · 0003 gapless numbering · 0004 derived status · 0005 idempotency · 0006 MCP as a peer surface
- [ ] `docs/RUNBOOK.md`: how to deploy, roll back, rotate secrets, read a trace

**Done when:** each ADR states context, options, decision and consequences in one page.

### T23 · README and demo video — 4h
- [ ] Problem in three sentences, demo video at the top, live link with demo credentials
- [ ] Architecture diagram, the invariants table, the published numbers
- [ ] What is deliberately out of scope, and known limitations
- [ ] Four-minute video: create and send an invoice, record a payment through the agent with the elicitation prompt, show the aging report, show a trace

**Done when:** someone who reads only the README understands what was built and why.

---

## Definition of finished

- [ ] Public repository, green CI, deployed and reachable
- [ ] Backend coverage ≥ 85%
- [ ] All nine invariants have named passing tests
- [ ] Six ADRs written
- [ ] Demo video under five minutes
- [ ] README opens with the problem, not the stack

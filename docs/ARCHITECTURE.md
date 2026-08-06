# ARCHITECTURE — Diarra

## 1. Shape

A modular monolith. One codebase, one database, three entry points that share the same
domain and service layer.

```
                    Human user                    AI agent
                        |                             |
                   Next.js web                  MCP client
                        |                             |
                        v                             v
              +---------------------+     +----------------------+
              |  FastAPI REST API   |     |  MCP server          |
              |  /api/v1            |     |  Streamable HTTP     |
              +----------+----------+     +-----------+----------+
                         |                            |
                         +------------+---------------+
                                      v
                         +--------------------------+
                         |  services/  (use cases)  |
                         +--------------------------+
                                      v
                         +--------------------------+
                         |  domain/   pure rules    |
                         +--------------------------+
                                      v
                         +--------------------------+
                         |  db/  models, repos      |
                         +--------------------------+
                                      |
                    +-----------------+-----------------+
                    v                                   v
              PostgreSQL 16                      Redis (cache, locks,
                                                  arq job queue)
                                      ^
                                      |
                              arq worker: recurring
                              invoices, overdue sweep
```

The point of this shape, and the thing to say in an interview: **the MCP server is not a
second implementation.** It calls the same use cases as the REST API, so a business rule
cannot drift between the two surfaces.

---

## 2. Layout

```
diarra/
├── CLAUDE.md
├── Makefile
├── docker-compose.yml
├── .env.example
├── docs/
│   ├── SPEC.md
│   ├── ARCHITECTURE.md
│   ├── ROADMAP.md
│   └── adr/
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   ├── src/diarra/
│   │   ├── core/          config, security, logging, telemetry, errors
│   │   ├── domain/        pure business rules — no framework imports
│   │   │   ├── money.py
│   │   │   ├── invoice.py      status derivation, totals
│   │   │   └── numbering.py
│   │   ├── db/            SQLAlchemy models, repositories, session
│   │   ├── services/      use cases, transaction boundaries
│   │   ├── api/           FastAPI app, routers, schemas, dependencies
│   │   ├── mcp/           MCP server, tools, auth
│   │   └── worker/        arq tasks
│   └── tests/
│       ├── unit/          no database
│       └── integration/   testcontainers Postgres
├── web/                   Next.js 15, TypeScript
├── scripts/               seed data, k6 load test
└── .github/workflows/ci.yml
```

**Dependency direction is inward only.** `api → services → domain`, `db → domain`.
Nothing in `domain/` imports SQLAlchemy, FastAPI, or the MCP SDK. If it does, the design
broke — fix the layering before continuing.

---

## 3. Key technical decisions

Each of these gets an ADR in `docs/adr/`.

### Money as integer minor units
Floats cannot represent 0.1 exactly, and `Decimal` invites accidental float coercion at
serialisation boundaries. Storing pesewas as `int` removes the class of bug entirely.
Quantities are integer thousandths; tax rates are basis points. Rounding happens once,
explicitly, in `domain/money.py`, using banker's rounding.

### Gapless invoice numbering
Regulators and accountants expect no gaps. A Postgres sequence would leak numbers on
rollback, so numbering uses a per-organisation counter row locked with `SELECT … FOR UPDATE`
inside the same transaction that inserts the invoice, backed by a unique constraint on
`(org_id, number)`. The number is allocated on **send**, not on create, so abandoned drafts
consume nothing. There is a concurrency test that fires N simultaneous sends and asserts the
resulting numbers are exactly `1..N`.

### Derived status
Storing `status` as a mutable column invites drift between it and the payment rows. It is a
pure function of `(sent_at, voided_at, amount_paid, total, due_date, today)`, computed in
`domain/invoice.py`, persisted only as a denormalised read cache and recomputed on every
write that could affect it. `amount_paid` is maintained transactionally with payment inserts.

### Idempotency
`POST /payments` requires an `Idempotency-Key` header. The key, the request digest and the
response are stored; a replay returns the stored response. Recurring invoice generation uses
a different mechanism — a unique constraint on `(template_id, period_key)` — because the
natural key is available and is stronger than a client-supplied header.

### Modular monolith, not microservices
One team of one. Service boundaries inside a process cost nothing to move; distributed
boundaries cost a great deal to move. The seams are drawn at `services/` so the split is
possible later. The conditions that would justify splitting are named in ADR 0002.

### MCP as a peer surface
The MCP server mounts as a separate ASGI application sharing the process, database session
factory and service layer. It is separately routable so it can be deployed alone later.

---

## 4. Security model

| Concern | Approach |
|---|---|
| Password storage | Argon2id via `argon2-cffi` |
| Session | Short-lived access JWT (15 min) + rotating refresh token stored hashed |
| Authorisation | Membership and role resolved per request from the authenticated subject; `org_id` in a body is never trusted |
| Tenant isolation | Every repository query is scoped by `org_id`; a cross-tenant read returns 404 |
| MCP tokens | OAuth 2.1 resource server; the token audience must name this server; tokens are never forwarded anywhere |
| Scopes | `invoices:read` baseline, `invoices:write` obtained through a step-up flow |
| Uploads | Content-type allowlist, 10 MB cap, stored under a random key, never served from the app origin |
| Rate limiting | Redis token bucket per principal and per IP |
| Audit | Every mutation and every MCP tool call writes an `AuditEvent` |

---

## 5. Observability

- **Tracing:** OpenTelemetry spans across API, services, database and MCP tool calls.
  Each span carries `org_id` and `principal`.
- **Logging:** `structlog`, JSON, every line carrying `request_id` and `org_id`.
- **Metrics:** Prometheus — request rate, latency histogram, error rate, per-tool MCP call
  count, background job duration.
- **Health:** `/healthz` (liveness) and `/readyz` (database and Redis reachable).

---

## 6. Testing strategy

| Layer | Tool | What it covers |
|---|---|---|
| Domain | pytest + Hypothesis | Totals, rounding, status derivation, money invariants |
| Repositories and services | pytest + testcontainers Postgres | Real SQL, real constraints, real transactions |
| API | httpx `ASGITransport` | Every endpoint including error paths and authorisation |
| Concurrency | pytest with parallel tasks | Gapless numbering, idempotent payments |
| MCP | integration test driving a real client session | Every tool, scope challenge, elicitation path |
| Web | Playwright | Three journeys: create and send an invoice, record a payment, read the aging report |
| Load | k6 | The published latency and throughput numbers |

Integration tests never mock the database. Unit tests never touch it.

---

## 7. Deployment

Multi-stage Docker images — one for the backend (API, MCP and worker share it, differing by
command), one for the web. Postgres and Redis are managed services in production.

GitHub Actions: `ruff` → `mypy --strict` → unit tests → integration tests → build images →
vulnerability scan → deploy to Fly.io on green `main`.

Migrations run as a release command before the new revision takes traffic. Every migration
is reversible, so a rollback is a redeploy of the previous image plus `alembic downgrade`.

# CLAUDE.md — operating manual for the coding agent

You are implementing **Diarra**, an invoicing and cash-flow platform for small businesses,
exposed through **two interfaces on one domain**: a REST API with a web UI for humans, and
an **MCP server** for AI agents.

Read these before doing anything:

1. `docs/SPEC.md` — what to build (domain, invariants, endpoints, MCP tools)
2. `docs/ARCHITECTURE.md` — how it is layered and where code goes
3. `docs/ROADMAP.md` — the ordered task list you work through

**How you work:** open `docs/ROADMAP.md`, take the first unchecked task, implement it fully
(code + tests + docs), verify the acceptance criteria, then tick the box. One task per
commit. Do not skip ahead, and do not start a task while the previous one is failing.

---

## Commands

```bash
make up             # start postgres + redis
make install        # install backend deps (uv) and web deps (pnpm)
make migrate        # apply alembic migrations
make revision m="…" # create a new migration (autogenerate)
make dev            # run api + worker + web with reload
make test           # pytest with coverage
make test-int       # integration tests (testcontainers, needs docker)
make lint           # ruff check + ruff format --check
make types          # mypy --strict
make check          # lint + types + test  — must pass before any commit
make mcp            # run the MCP server alone, for MCP Inspector
```

If a command does not exist yet, create it in the `Makefile` as part of the task that needs it.

---

## Non-negotiable rules

These are invariants of the project. Violating one is a bug even if tests pass.

1. **Money is integer minor units.** Every monetary value is an `int` of the currency's
   smallest unit (pesewas, cents). `float` and `Decimal` never touch a money field in the
   database or in an API payload. Formatting to a decimal string happens in the UI only.
2. **Invoice numbers are gapless per organisation.** Allocation goes through a per-org
   Postgres sequence row locked with `SELECT … FOR UPDATE`, plus a unique constraint on
   `(org_id, number)`. There is a concurrency test for this; it must stay green.
3. **Invoice status is derived, never freely assigned.** It is computed from payments and
   dates by `domain/invoice.py`. No endpoint sets `status` directly except `void`.
4. **Every write endpoint is authorised.** Resolve the caller's membership and role for the
   target organisation on every request. Never trust an `org_id` from the request body.
5. **All I/O is async.** `async def` endpoints, async SQLAlchemy sessions, `httpx.AsyncClient`.
   No blocking calls inside the event loop.
6. **Migrations are reversible.** Every Alembic revision implements `downgrade()`. Never
   edit a migration that has been committed; add a new one.
7. **Secrets come from the environment.** Nothing sensitive in code, in tests, or in git.
   `.env.example` documents every variable; `.env` is gitignored.
8. **Every endpoint and every MCP tool has a test.** No exceptions, including error paths.
9. **`make check` passes before every commit.** Do not commit red.

---

## Layering rules

```
domain/    pure Python. No SQLAlchemy, no FastAPI, no I/O. Business rules and invariants.
db/        SQLAlchemy models and repositories. Knows domain, knows nothing about HTTP.
services/  use cases. Owns transaction boundaries. The single place a rule is applied.
api/       FastAPI routers, Pydantic schemas, dependencies. Thin — orchestration only.
mcp/       MCP server. Calls the same services as api/. Never re-implements a rule.
worker/    arq background tasks. Same rule: reuse services, do not duplicate logic.
core/      config, security, logging, telemetry, error handling.
```

Dependencies point inward only: `api → services → domain` and `services → db → domain`.
`mcp` and `worker` sit at the same level as `api`. If you find yourself importing FastAPI
inside `domain/`, or writing a rule in a router, the design is wrong — stop and fix the
layering before continuing.

**Business logic never lives in a router.** A router validates input, calls a service,
maps the result to a response schema. If a router body exceeds roughly 20 lines, extract.

---

## Conventions

- Python 3.12, `uv` for dependency management, `ruff` for lint and format, `mypy --strict`.
- Pydantic v2 schemas in `api/schemas/`, suffixed `In` / `Out` (`InvoiceCreateIn`, `InvoiceOut`).
- SQLAlchemy 2.0 declarative with `Mapped[...]` annotations. UUID v7 primary keys.
- All timestamps are timezone-aware UTC. Column names end in `_at`.
- Errors use RFC 9457 `application/problem+json` via a single exception handler.
- Pagination is cursor-based. Never `OFFSET`.
- Tests: `tests/unit/` needs no database; `tests/integration/` uses testcontainers Postgres.
- Frontend: TypeScript strict, TanStack Query for server state, Zod schemas shared in `web/src/lib/schemas.ts` mirroring the API.
- Commits: conventional commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).

---

## Definition of done for a task

A task is complete only when all of these hold:

- [ ] The acceptance criteria in `docs/ROADMAP.md` are satisfied
- [ ] Unit tests cover the logic; integration tests cover the endpoint or tool
- [ ] `make check` passes
- [ ] New environment variables are added to `.env.example`
- [ ] Migrations, if any, apply and roll back cleanly
- [ ] Public behaviour changes are reflected in `docs/SPEC.md`
- [ ] The checkbox in `docs/ROADMAP.md` is ticked

---

## Do not

- Do not add features that are not in `docs/SPEC.md`. Propose them; do not build them.
- Do not split this into microservices. It is a modular monolith by decision — see `docs/adr/0002`.
- Do not add Kubernetes, a service mesh, Kafka, or a message broker beyond Redis.
- Do not introduce an ORM call inside `domain/`.
- Do not use `float` for money, anywhere, ever.
- Do not mock the database in integration tests — use testcontainers.
- Do not write a `sleep()` in a test; wait on a condition.
- Do not commit generated artefacts, `.env`, or `node_modules`.

---

## MCP-specific guidance

The MCP server is the part a reviewer will look at hardest. Get these right:

- **Few tools, well named.** Five is the target. Each has a strict JSON schema and a
  description written for a model, not for a human reader.
- **Compact results.** Tool responses are summaries, not database dumps. Paginate. A tool
  that can return 40,000 tokens of JSON is a defect.
- **Actionable errors.** When a tool fails, the message tells the agent what to do next.
- **Write tools require elevation.** Read tools work with the baseline scope. Write tools
  return `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="invoices:write"`
  so the client performs a step-up authorization flow.
- **`record_payment` asks the human first.** Use the client's elicitation capability to
  confirm before mutating. If the client does not support elicitation, refuse and say so.
- **Audience validation.** The server validates that the access token was issued for it.
  Never accept or forward a token issued for something else.

Test MCP tools with the MCP Inspector and with integration tests that drive the server through a real client session.

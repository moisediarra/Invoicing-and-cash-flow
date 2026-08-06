# Diarra

> Invoicing and cash-flow for small businesses — usable by people **and** by AI agents.

<!-- TODO: embed the 4-minute demo video here. Reviewers rarely clone. -->

**Live demo:** _TODO_ · **Demo account:** _TODO_

---

## The problem

A small business owner keeps invoices in a spreadsheet, receives payments through cash,
bank transfer and mobile money, and cannot reliably answer the only question that matters:
*how much am I owed, and who is late?*

Diarra answers it. And because the same domain is exposed over the **Model Context Protocol**,
the owner can ask an AI agent instead of clicking through screens — with the agent required
to get human confirmation before it records anything.

---

## What this demonstrates

| | |
|---|---|
| **Full-stack** | FastAPI + PostgreSQL backend, Next.js + TypeScript frontend, both deployed |
| **API design** | Versioned REST, cursor pagination, RFC 9457 errors, generated OpenAPI, idempotency keys |
| **MCP** | An MCP server on the same domain: OAuth 2.1 resource server, scope step-up, elicitation before writes |
| **Production-grade** | Reversible migrations, 85%+ coverage, OpenTelemetry tracing, CI/CD, health checks, audit log |
| **Correctness** | Nine named invariants, each with a test — including gapless invoice numbering under concurrency |

---

## Architecture

_TODO: insert the C4 level-2 diagram._

One modular monolith. The REST API and the MCP server are two entry points over the **same**
service layer, so a business rule cannot drift between them. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## The three hard problems

**Gapless invoice numbering under concurrency.** Accountants expect no gaps, and a Postgres
sequence leaks numbers on rollback. Numbers are allocated from a per-organisation counter
locked with `SELECT … FOR UPDATE` inside the send transaction, guarded by a unique
constraint. A test fires twenty simultaneous sends and asserts the result is exactly 1–20.
→ [ADR 0003](docs/adr/0003-gapless-invoice-numbering.md)

**Money that is always exact.** Every monetary value is an integer of the currency's minor
unit. Quantities are thousandths, tax rates are basis points, and rounding happens once,
explicitly, with banker's rounding. No float touches a money field anywhere.
→ [ADR 0001](docs/adr/0001-money-as-integer-minor-units.md)

**Payments that survive a retry.** `POST /payments` requires an `Idempotency-Key`; the key,
the request digest and the response are stored, so a replay returns the original response
rather than double-charging the customer's balance.
→ [ADR 0005](docs/adr/0005-idempotency.md)

---

## Numbers

_TODO: fill in from the k6 run in `scripts/load/`._

| Measurement | Result |
|---|---|
| p99, invoice list over 1,000 invoices | _TODO_ |
| p99, cash-flow report | _TODO_ |
| Sustained throughput, read mix | _TODO_ |
| Backend test coverage | _TODO_ |
| One optimisation, before → after | _TODO_ |

---

## Running it

```bash
cp .env.example .env
make up          # postgres + redis
make install
make migrate
make dev         # api :8000 · mcp :8001 · web :3000
```

Point an MCP client at `http://localhost:8001/mcp`, or inspect it with the MCP Inspector.

---

## Deliberately out of scope

Tax filing, payroll, double-entry accounting, bank feeds, currency conversion, and payment
processing. Diarra **records** payments; it never moves money. No microservices, no Kubernetes
— the reasoning is in [ADR 0002](docs/adr/0002-modular-monolith.md).

## Known limitations

_TODO: be honest here. This section does more for credibility than another feature._

---

## Documentation

- [`docs/SPEC.md`](docs/SPEC.md) — domain, invariants, endpoints, MCP tools
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — layering, decisions, security, testing
- [`docs/ROADMAP.md`](docs/ROADMAP.md) — the build plan
- [`docs/adr/`](docs/adr/) — architecture decision records

## Licence

MIT
# Invoicing-and-cash-flow

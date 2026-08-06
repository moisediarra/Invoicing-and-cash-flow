# SPEC — Diarra

Invoicing and cash-flow for small businesses, exposed on one domain through two interfaces:
a REST API consumed by a web UI, and an MCP server consumed by AI agents.

This document is the source of truth for behaviour. If the code disagrees with this file,
one of them is wrong — decide which, then fix it and update this file in the same commit.

---

## 1. Why this exists

A small business owner has invoices in a spreadsheet, payments arriving through three
channels, and no reliable answer to "how much am I owed and who is late". Diarra answers that,
and — because the same domain is exposed over MCP — the owner can also just ask an agent.

**Out of scope, deliberately:** tax filing, payroll, accounting ledgers, bank feeds,
multi-currency conversion, payment processing. Diarra *records* payments; it never moves money.

---

## 2. Roles and permissions

Every user acts inside an organisation. Permissions are per membership, not global.

| Capability | owner | accountant | viewer |
|---|:--:|:--:|:--:|
| View invoices, customers, reports | ✅ | ✅ | ✅ |
| Create and edit draft invoices | ✅ | ✅ | — |
| Send, void invoices | ✅ | ✅ | — |
| Record payments | ✅ | ✅ | — |
| Manage customers | ✅ | ✅ | — |
| Invite members, change roles | ✅ | — | — |
| Delete the organisation | ✅ | — | — |

An `org_id` supplied by the client is never trusted. The caller's membership is resolved
from the authenticated subject and the path resource on every request.

---

## 3. Domain model

All monetary amounts are **integer minor units** (pesewas for GHS, cents for USD).
All timestamps are timezone-aware UTC. All primary keys are UUID v7.

### Organisation
`id`, `name`, `currency` (ISO 4217, fixed at creation), `invoice_prefix` (e.g. `INV`),
`created_at`

### User
`id`, `email` (unique, citext), `password_hash`, `full_name`, `created_at`

### Membership
`id`, `org_id`, `user_id`, `role` (`owner|accountant|viewer`), `created_at`
Unique on `(org_id, user_id)`.

### Customer
`id`, `org_id`, `name`, `email`, `phone`, `address`, `archived_at`, `created_at`

### Invoice
`id`, `org_id`, `customer_id`, `number` (string, e.g. `INV-000042`), `currency`,
`issue_date`, `due_date`, `status`, `notes`, `subtotal`, `tax_total`, `total`,
`amount_paid`, `voided_at`, `sent_at`, `created_at`, `updated_at`

Unique on `(org_id, number)`.

### InvoiceLineItem
`id`, `invoice_id`, `position`, `description`, `quantity` (integer thousandths, so 1.5 → 1500),
`unit_price` (minor units), `tax_rate_bp` (basis points, so 15% → 1500), `line_total`

### Payment
`id`, `org_id`, `invoice_id`, `amount`, `method` (`cash|bank_transfer|mobile_money|card|other`),
`reference`, `received_at`, `recorded_by`, `created_at`

### RecurringTemplate
`id`, `org_id`, `customer_id`, `cadence` (`weekly|monthly|quarterly`), `next_run_on`,
`active`, plus the line items to copy

### GeneratedInvoiceRun
`id`, `template_id`, `period_key` (e.g. `2026-08`), `invoice_id`, `created_at`
Unique on `(template_id, period_key)` — this is what makes generation idempotent.

### Attachment
`id`, `org_id`, `invoice_id`, `filename`, `content_type`, `size_bytes`, `storage_key`, `created_at`

### AuditEvent
`id`, `org_id`, `actor_user_id`, `action`, `entity_type`, `entity_id`, `payload`, `created_at`

---

## 4. Invariants

These are the rules that make the system correct. Each one has a named test.

| # | Invariant | Test |
|---|---|---|
| I1 | `total == subtotal + tax_total`, and `subtotal == sum(line_total)` | `test_invoice_totals_consistent` |
| I2 | `line_total == round(quantity × unit_price / 1000)` then tax applied at `tax_rate_bp` | `test_line_total_rounding` |
| I3 | Invoice numbers are gapless and unique per organisation under concurrency | `test_numbering_is_gapless_under_concurrency` |
| I4 | `amount_paid == sum(payments.amount)` for that invoice, always | `test_amount_paid_matches_payments` |
| I5 | Status is derived: see the table below. Never assigned directly except `void`. | `test_status_derivation` |
| I6 | A payment cannot be recorded against a `draft` or `void` invoice | `test_payment_rejected_on_draft_or_void` |
| I7 | Total payments may not exceed the invoice total (no overpayment) | `test_overpayment_rejected` |
| I8 | Recurring generation is idempotent per `(template, period)` | `test_recurring_generation_idempotent` |
| I9 | No money value is ever a float at any boundary | `test_no_float_in_money_fields` |

### Status derivation

| Condition | Status |
|---|---|
| `voided_at` is set | `void` |
| `sent_at` is null | `draft` |
| `amount_paid == 0` and `due_date >= today` | `sent` |
| `amount_paid == 0` and `due_date < today` | `overdue` |
| `0 < amount_paid < total` and `due_date >= today` | `partially_paid` |
| `0 < amount_paid < total` and `due_date < today` | `overdue` |
| `amount_paid >= total` | `paid` |

---

## 5. REST API

Base path `/api/v1`. Auth is a bearer JWT. Errors are RFC 9457 `application/problem+json`.
List endpoints are cursor-paginated: `?limit=50&cursor=…` returning `{items, next_cursor}`.

### Auth
| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register` | Creates a user and their first organisation |
| POST | `/auth/login` | Returns access + refresh tokens |
| POST | `/auth/refresh` | Rotates the refresh token |
| GET | `/auth/me` | Current user and memberships |

### Organisations
| Method | Path | Role |
|---|---|---|
| POST | `/orgs` | any authenticated |
| GET | `/orgs/{org_id}` | member |
| POST | `/orgs/{org_id}/members` | owner |
| PATCH | `/orgs/{org_id}/members/{user_id}` | owner |

### Customers
| Method | Path | Role |
|---|---|---|
| GET | `/orgs/{org_id}/customers` | member |
| POST | `/orgs/{org_id}/customers` | accountant+ |
| PATCH | `/orgs/{org_id}/customers/{id}` | accountant+ |
| DELETE | `/orgs/{org_id}/customers/{id}` | accountant+ (archives, never hard-deletes) |

### Invoices
| Method | Path | Role | Notes |
|---|---|---|---|
| GET | `/orgs/{org_id}/invoices` | member | Filters: `status`, `customer_id`, `due_before`, `due_after`, `q` |
| POST | `/orgs/{org_id}/invoices` | accountant+ | Creates a draft; allocates no number yet |
| GET | `/orgs/{org_id}/invoices/{id}` | member | |
| PATCH | `/orgs/{org_id}/invoices/{id}` | accountant+ | Draft only |
| POST | `/orgs/{org_id}/invoices/{id}/send` | accountant+ | Allocates the number, sets `sent_at`. Idempotent. |
| POST | `/orgs/{org_id}/invoices/{id}/void` | accountant+ | Only if `amount_paid == 0` |
| POST | `/orgs/{org_id}/invoices/{id}/attachments` | accountant+ | Multipart, 10 MB cap |

### Payments
| Method | Path | Role | Notes |
|---|---|---|---|
| POST | `/orgs/{org_id}/invoices/{id}/payments` | accountant+ | Requires `Idempotency-Key` |
| GET | `/orgs/{org_id}/payments` | member | |

### Reports
| Method | Path | Returns |
|---|---|---|
| GET | `/orgs/{org_id}/reports/cashflow?from=&to=` | Invoiced, collected, outstanding per period |
| GET | `/orgs/{org_id}/reports/aging` | Outstanding bucketed 0–30 / 31–60 / 61–90 / 90+ days |

---

## 6. MCP server

Transport: Streamable HTTP. Authorization: OAuth 2.1 resource server with audience
validation. Scopes: `invoices:read` (baseline) and `invoices:write` (step-up).

Every tool result is compact and paginated. Tool descriptions are written for a model.

| Tool | Scope | Behaviour |
|---|---|---|
| `search_invoices` | read | Filters by status, customer name, due date range. Returns at most 25 rows: number, customer, total, amount due, status, due date. Includes `next_cursor` when truncated. |
| `get_invoice` | read | Full detail for one invoice including line items and payments. |
| `cashflow_summary` | read | For a period: total invoiced, total collected, outstanding, and the aging buckets. One small object. |
| `list_overdue_customers` | read | Customers with overdue invoices, ordered by amount owed, with days overdue. |
| `record_payment` | **write** | Records a payment. **Must** confirm with the human through elicitation before mutating. Returns the new invoice status. |

### Behaviour requirements

- A read tool called with a token lacking `invoices:read` returns `401`.
- `record_payment` called with a baseline token returns `403` with
  `WWW-Authenticate: Bearer error="insufficient_scope", scope="invoices:write"`.
- `record_payment` on a client without elicitation support refuses and explains why.
- Every tool call writes an `AuditEvent` with the resolved principal — not the token.
- A tool that would return more than 25 items truncates and says so in the result.

---

## 7. Error model

All errors are `application/problem+json`:

```json
{
  "type": "https://diarra.dev/problems/insufficient-role",
  "title": "Insufficient role",
  "status": 403,
  "detail": "Recording a payment requires the accountant role.",
  "instance": "/api/v1/orgs/01J.../invoices/01J.../payments"
}
```

| Type slug | Status | When |
|---|---|---|
| `validation-failed` | 422 | Request body fails schema or invariant validation |
| `not-authenticated` | 401 | Missing or invalid token |
| `insufficient-role` | 403 | Authenticated but role too low |
| `insufficient-scope` | 403 | MCP token lacks the required scope |
| `not-found` | 404 | Resource absent, or present in another organisation |
| `conflict` | 409 | Invariant violation, e.g. overpayment, void with payments |
| `rate-limited` | 429 | Too many requests |

A resource in another organisation returns `404`, never `403` — do not leak existence.

---

## 8. Non-functional targets

Publish these in the README with the k6 script that produced them.

| Target | Value |
|---|---|
| p99 latency, invoice list, 1,000 invoices | < 150 ms |
| p99 latency, cashflow report | < 300 ms |
| Sustained throughput, read mix | ≥ 200 req/s on one container |
| Test coverage, backend | ≥ 85% |
| Cold start to healthy | < 10 s |

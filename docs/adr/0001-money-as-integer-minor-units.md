# ADR 0001 — Money as integer minor units

- **Status:** accepted
- **Date:** 2026-08-06

## Context

Diarra computes invoice totals, tax and outstanding balances. These figures are shown to
business owners and reconciled against real bank and mobile-money statements. A rounding
error of one pesewa is a support ticket; a systematic one destroys trust in the product.

Three representations are available in Python and PostgreSQL: binary floating point,
arbitrary-precision decimal, and integers of the currency's smallest unit.

## Options considered

### Option A — `float` / `double precision`
Fast and native everywhere. But binary floating point cannot represent 0.10 exactly, so
sums drift, and equality comparisons on money become unreliable. Rejected outright.

### Option B — `Decimal` / `NUMERIC`
Exact for decimal arithmetic and the conventional choice in financial software. However,
`Decimal` silently coerces to `float` at several boundaries — JSON serialisation, some
driver paths, NumPy interop, careless `round()` calls — and each coercion is invisible in
review. Precision and scale must also be enforced consistently across every column.

### Option C — integer minor units
Store 12.34 GHS as the integer 1234. Arithmetic is exact by construction, equality is
trivially correct, and no boundary can silently degrade precision because there is no
fractional part to lose.

## Decision

**Every monetary value is an `int` of the currency's smallest unit.** Quantities are
integer thousandths (1.5 → 1500) and tax rates are basis points (15% → 1500), so no
fractional intermediate is ever needed. Rounding occurs exactly once per line item, in
`domain/money.py`, using banker's rounding, and is covered by property-based tests.
Conversion to a human-readable decimal string happens only in the presentation layer.

## Consequences

**Positive.** Arithmetic is exact and testable. A whole class of bug becomes impossible
rather than merely unlikely. Database comparisons and aggregations are trivially correct.
The invariant "no float in a money field" is mechanically checkable, and is test I9.

**Negative.** Every read and write crosses a conversion boundary, which is one more place
to make a mistake — mitigated by a single `Money` value object that owns all conversion.
Developers unfamiliar with the convention will misread raw database values. Currencies with
different exponents (JPY has none, KWD has three) require the exponent to be carried
alongside the amount rather than assumed to be two.

**Revisit when.** Diarra needs multi-currency conversion with fractional exchange rates, or
per-unit prices requiring more than three decimal places. Neither is in scope today.

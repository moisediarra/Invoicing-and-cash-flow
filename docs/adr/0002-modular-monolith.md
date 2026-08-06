# ADR 0002 — A modular monolith, not microservices

- **Status:** accepted
- **Date:** 2026-08-06

## Context

Diarra has three entry points — a REST API, an MCP server, and a background worker — over one
domain. A common instinct is to make each a separate deployable service, and a portfolio
project is often tempted to do so because distributed architecture looks impressive.

The real constraints: one developer, a three-week budget, no production traffic, and a
requirement that a business rule cannot diverge between the human interface and the agent
interface.

## Options considered

### Option A — Separate services per surface
API, MCP and worker as independent deployables, each with its own database access or a
shared data service, communicating over HTTP or a broker.

Attractive because it demonstrates familiarity with distributed systems and allows
independent scaling. Costly because it introduces network failure between components that
have no reason to fail independently, requires distributed tracing merely to debug a single
request, forces either a shared database (the worst of both worlds) or an API between
services that is pure overhead at this size, and makes a transaction spanning an invoice and
its payment into a distributed-consistency problem that does not otherwise exist.

### Option B — Modular monolith
One codebase and one process image, with enforced internal boundaries: `domain/` holds pure
rules, `services/` holds use cases and owns transaction boundaries, and the three entry
points are thin adapters over `services/`. Deployed as one image run with different commands.

## Decision

**A modular monolith with the seams drawn at `services/`.** The MCP server and the REST API
are peer adapters over the same use cases; neither re-implements a rule. Dependency
direction is enforced inward (`api → services → domain`), so the boundaries are real rather
than aspirational.

## Consequences

**Positive.** A payment insert and the balance update it implies share one database
transaction, so invariant I4 holds by construction rather than by eventual reconciliation.
Debugging a request means reading one stack trace. Deployment is one image. And because the
seams are already drawn at the service layer, extracting a service later is a refactor
rather than a rewrite.

**Negative.** The whole application scales as a unit — a burst of MCP traffic consumes
capacity the web API might want. A slow background job in the same image competes for
resources unless run separately, which is why the worker uses a distinct command. There is
no technology heterogeneity: everything is Python 3.12.

**Revisit when.** Any of these becomes true: the MCP surface needs to scale independently by
more than roughly 5× the web surface; a second team owns one surface end to end; or a
compliance boundary requires the agent-facing surface to run in a different trust zone.
Until one of those holds, splitting would add cost and remove correctness guarantees.

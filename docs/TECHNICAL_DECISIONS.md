# Technical Decisions

Short architecture decision records. Each one states the context, the decision
and what it costs us.

## 1. Modular monolith, not microservices

**Context.** The original was a flat FastAPI app; the brief warns against
overengineering. **Decision.** One deployable backend image with strict module
boundaries (`app/modules/*`), run as two processes: `api` and `worker`.
**Consequence.** One image, one migration history, one test suite. A module
can be extracted later because modules only talk through services, never
through each other's routers.

## 2. Separate worker process with a Postgres advisory lock

**Context.** APScheduler inside the API duplicated jobs per uvicorn worker.
**Decision.** `python -m app.worker` runs the monitoring cycle and the recovery
queue. On Postgres it takes `pg_try_advisory_lock`; a second worker waits as a
hot standby. Recovery executions are claimed with `SELECT … FOR UPDATE SKIP
LOCKED`. **Consequence.** No Redis/Celery needed; API workers can scale freely.

## 3. Services own queries; no generic repository layer

**Context.** The brief asks for service/repository/schema/API layers.
**Decision.** `AsyncSession` already is a unit of work + identity map. A
generic `Repository[T]` would only wrap `session.get/add`. Each module's
`service.py` holds named query functions (the repository role) plus business
rules. **Consequence.** Fewer indirections; queries are still in one place per
module and are unit-testable.

## 4. Deterministic simulation

**Context.** Original metrics used unseeded `random`. **Decision.** A
simulated agent's sample is a pure function of `(server.seed, tick, active
fault)`: baseline + slow sine drift + `random.Random(f"{seed}:{tick}")`
noise, then a scenario overlay. **Consequence.** Same inputs → same metrics;
tests assert exact detection behaviour; demos are repeatable.

## 5. Raw samples + hourly rollups

**Context.** Unbounded `metrics` table. **Decision.** `metric_samples` (raw,
default 3-day retention) and `metric_hourly` (upserted on every ingest, default
90-day retention). Analytics read rollups only; charts ≤1 h read raw.
**Consequence.** Analytics cost is O(servers × hours), independent of sample
rate. Two writes per sample, which is acceptable at this scale.

## 6. Availability definition

A sample is *available* when heartbeat received ∧ health check passed ∧
primary service up. Availability = `available_samples / total_samples` over the
window, per server, aggregated by summing numerators and denominators (never
by averaging percentages). Windows with zero samples report `null`, not 100 %.

MTTD = `detected_at − onset_at` (onset = first breaching sample, or fault
injection time for simulated faults). MTTR = `resolved_at − detected_at`.
Both are means over incidents *resolved within the window*.

## 7. Authentication: JWT in an httpOnly cookie, plus Bearer

**Decision.** `POST /api/v1/auth/login` sets an httpOnly, `SameSite=Strict`
cookie containing a short-lived JWT (HS256, 60 min) and also returns the token
for API clients (Swagger, Locust, scripts). Mutating cookie-authenticated
requests must carry `X-Requested-With: urbanbank` (CSRF mitigation; browsers
can't set it cross-site without CORS approval). Passwords: bcrypt.
**Consequence.** No token in `localStorage`; no refresh-token machinery —
re-login after expiry is acceptable for an operations console.

## 8. Roles

| Role | Can |
|---|---|
| `admin` | everything, incl. users and settings |
| `engineer` | incidents, recovery, simulation, alert rules |
| `responder` | incidents, recovery |
| `observer` | read-only |

Enforced server-side by `require_permission(...)`; the UI hides controls but is
never the enforcement point.

## 9. SQLite for unit tests, Postgres everywhere else

**Decision.** Tests run against `sqlite+aiosqlite` (in-memory) so they need no
services; only portable SQLAlchemy types are used, and partial indexes are
declared for both dialects. CI additionally runs the suite against Postgres
via a service container. **Risk.** Dialect differences — mitigated by the
Postgres CI job and by the advisory-lock path being dialect-guarded.

## 10. Frontend stack kept, component library trimmed

**Decision.** Keep React 18 + Vite + Tailwind + TanStack Query + Recharts +
Radix primitives. Remove ~45 unused generated components.
Own design tokens (CSS variables) for a light "paper" and dark "graphite"
theme; Inter + JetBrains Mono self-hosted via `@fontsource` (no CDN at runtime).

## 11. No new heavyweight infrastructure

No Redis, Kafka, Elasticsearch, Terraform or service mesh. Live updates use
TanStack Query polling (5 s on operational pages) rather than SSE/websockets:
it works across multiple API replicas without a broker.

## 12. Real vs simulated metrics are separated

Simulated fleet metrics carry `agent_type = "simulated"` and are labelled in
the UI. Real metrics (API process CPU/RSS, DB pool, HTTP latency) come from
`/api/v1/health/platform` and Prometheus, and are shown separately.

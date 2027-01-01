# UrbanBank 2.0 — Architecture

UrbanBank is a **banking infrastructure reliability and automated incident
response platform**. It monitors (simulated) branch servers, detects failures
with configurable rules, opens incidents, runs controlled recovery runbooks and
only reports success after verifying the server is healthy again.

> UrbanBank is a demonstration platform. Branch servers are **simulated
> agents**; the platform's own containers are real and are monitored by
> Prometheus. It is not certified for production banking use.

## 1. Operational workflow

Every module maps onto one loop:

```
OBSERVE ──► DETECT ──► INVESTIGATE ──► RESPOND ──► RECOVER ──► VERIFY ──► LEARN
metrics     alert       incident        runbook     adapter     health     analytics
collector   rules       timeline,       execution   actions     probe +    MTTD/MTTR,
            dedupe      notes, assign   (RBAC)                  rule eval  availability
```

## 2. Runtime components

```mermaid
flowchart LR
    Browser["Browser (Operator)"] -->|"HTTP :8080"| Frontend["frontend (nginx + React 18 SPA)"]
    Frontend -->|"/api/v1/*"| API["api (FastAPI, uvicorn)"]
    API -->|"SQLAlchemy Async"| Postgres[("PostgreSQL 16.4")]
    Worker["worker (python -m app.worker)"] -->|"pg_try_advisory_lock + FOR UPDATE SKIP LOCKED"| Postgres
    Prometheus["Prometheus :9090"] -->|"scrape /metrics"| API
    Prometheus -->|"scrape :9100/metrics"| Worker
    Prometheus -->|"scrape :9187"| Exporter["postgres-exporter"]
    Grafana["Grafana :3001"] -->|"PromQL"| Prometheus
```

| Component | Responsibility | Scales |
|---|---|---|
| `frontend` | Static React SPA served by unprivileged nginx; proxies `/api` to the API. | Horizontally |
| `api` | HTTP API under `/api/v1`, auth, RBAC, validation. **Never runs background jobs.** | Horizontally |
| `worker` | Monitoring cycle (collect → evaluate → alert → incident), recovery execution queue, retention. Holds a Postgres advisory lock so only one instance is active. | Active/standby |
| `migrate` | One-shot: `alembic upgrade head` + idempotent seed. | — |
| `postgres` | System of record. | Vertical |
| `prometheus`, `grafana`, `postgres-exporter` | Observability of the platform itself and of the simulated fleet. | — |

## 3. Backend layout (modular monolith)

```
backend/app/
├── core/          config, logging (JSON + request id), security (JWT, bcrypt),
│                  errors, middleware (request id, security headers), rate limit
├── db/            engine, session, declarative base
├── models/        SQLAlchemy models (one file per bounded context)
├── modules/
│   ├── auth/         login/logout/me, users admin, RBAC dependencies
│   ├── inventory/    branches + servers (directory, detail, metrics history)
│   ├── monitoring/   metric generator (simulated agents), collector, rule engine
│   ├── alerts/       alert rules CRUD, alert listing, acknowledge
│   ├── incidents/    lifecycle state machine, timeline, notes, assignment
│   ├── recovery/     runbooks, execution engine, adapters (simulation / allowlisted)
│   ├── simulation/   fault injection scenarios
│   ├── analytics/    availability, MTTD, MTTR, success rates
│   ├── audit/        audit trail
│   ├── dashboard/    overview aggregation
│   ├── settings/     monitoring configuration
│   └── health/       liveness, readiness, platform (real process) stats
├── observability/ Prometheus collectors shared by api and worker
├── main.py        app factory
├── worker.py      worker entrypoint
└── seed.py        reproducible demo data
```

Each module has `router.py` (HTTP only), `schemas.py` (Pydantic contracts) and
`service.py` (business logic and queries). The SQLAlchemy `AsyncSession` is the
unit of work; services own their queries (see TECHNICAL_DECISIONS §3).

## 4. Data model

```
users ─┐
       ├─< audit_events
branches ─< servers ─< metric_samples          (raw, short retention)
                   ├─< metric_hourly           (rollup, long retention)
                   ├─< fault_injections        (simulation state)
                   ├─< alerts >── alert_rules
                   └─< incidents ─< incident_events (timeline)
                                 ├─< alerts (grouped)
                                 └─< recovery_executions >── runbooks
settings (key/value JSON)
```

Schema migrations live in `backend/alembic/versions/` and ORM models in `backend/app/models/`.

## 5. Incident lifecycle

```mermaid
stateDiagram-v2
    [*] --> detected: Firing alert >= min_severity
    detected --> acknowledged: Operator ack
    detected --> investigating: Operator investigate
    detected --> recovery_in_progress: Runbook queued / auto-recovery
    acknowledged --> investigating: Operator investigate
    acknowledged --> recovery_in_progress: Runbook queued
    investigating --> recovery_in_progress: Runbook queued
    recovery_in_progress --> resolved: Fresh probe passes all rules
    recovery_in_progress --> investigating: Retries exhausted (escalated = true)
    resolved --> closed: Operator close
    resolved --> investigating: Reopen incident
    closed --> [*]
```

* `detected`: opened by the worker when a firing alert of severity ≥ the
  configured threshold has no open incident on that server.
* `recovery_in_progress`: a runbook execution is pending or running.
* `resolved`: only set by a **verified** recovery or by a user with an
  explicit resolution summary.
* Retries exhausted → `escalated` flag set, incident returns to
  `investigating`, and stays unresolved.

## 6. Recovery execution

1. Validate target (incident open, server exists, runbook applicable to category).
2. Authorize (role has `recovery:execute`; runbook `min_role`).
3. Record execution (`pending`) and timeline event.
4. Worker claims it (`FOR UPDATE SKIP LOCKED`), runs each step through the adapter.
5. Verify: take a fresh probe, evaluate every enabled rule against it.
6. Success only if no rule breaches and the adapter reports the fault cleared.
7. Update incident, record outcome, emit metrics.

Adapters: `SimulationAdapter` (default; mutates simulated fault state only) and
`AllowlistedHttpAdapter` (off by default; only calls operator-configured
endpoints whose action names are allowlisted). No adapter executes shell
commands.

## 7. Deployment targets

| Target | Status | Notes |
|---|---|---|
| Docker Compose | Primary | `docker compose up -d --build`; see [README.md](../README.md#installation-and-deployment) |
| Kubernetes (Kustomize) | Local demo | `k8s/overlays/local`; single-node clusters are **not** HA |
| GitHub Actions | CI | `.github/workflows/ci.yml` (backend, frontend, compose-smoke) |
| Jenkins | Optional CI/CD | `docker compose --profile ci up -d jenkins` on `:8081` |

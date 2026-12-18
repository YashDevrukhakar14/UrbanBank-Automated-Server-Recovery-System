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

```
                    ┌───────────────────────── docker compose network ─────────────────────────┐
 browser ──:8080──► │ frontend (nginx, static SPA) ──/api──► api (FastAPI, uvicorn N workers) │
                    │                                            │   ▲                          │
                    │                                            ▼   │ SQL                      │
                    │                                       postgres 16 ◄──── worker (single  │
                    │                                            ▲             leader, advisory│
                    │                                            │             lock)           │
                    │  prometheus ──scrape──► api:8000/metrics, worker:9100/metrics,           │
                    │                         postgres-exporter:9187                            │
                    │  grafana :3001 ──query──► prometheus                                      │
                    └───────────────────────────────────────────────────────────────────────────┘
 jenkins :8081 (compose profile "ci") ── builds/tests/images ── deploys via compose or kubectl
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

```
           ┌──────────────────────────────────────────────────────┐
detected ──► acknowledged ──► investigating ──► recovery_in_progress ──► resolved ──► closed
   │              │                ▲                   │                   │
   └──────────────┴────────────────┴── recovery failed ┘                   └─ reopen ─► investigating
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
| Docker Compose | Primary | `docker compose up -d`; see QUICK_START.md |
| Kubernetes (kustomize) | Optional | `k8s/overlays/local`; single-node clusters are **not** HA |
| Ansible | Optional | Prepares a Linux host and deploys the compose stack |
| Jenkins | CI/CD | `docker compose --profile ci up -d jenkins` on :8081 |

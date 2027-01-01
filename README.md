<div align="center">

# UrbanBank — Automated Server Recovery System

**Banking infrastructure reliability, incident response, and verified self-healing operations.**

A containerized SRE demonstration console pairing deterministic simulated branch telemetry with real FastAPI services, a leader-elected monitoring worker, PostgreSQL 16 concurrency control, Prometheus/Grafana observability, and multi-stage CI/CD pipelines.

[![CI](https://img.shields.io/github/actions/workflow/status/YashDevrukhakar14/UrbanBank-Automated-Server-Recovery-System/ci.yml?branch=main&style=flat-square&color=0b1f3a&label=CI)](https://github.com/YashDevrukhakar14/UrbanBank-Automated-Server-Recovery-System/actions)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-1d5b9b?style=flat-square&logo=python&logoColor=white)](backend/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async-0e7490?style=flat-square&logo=fastapi&logoColor=white)](backend/app/main.py)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-1e3a5f?style=flat-square&logo=postgresql&logoColor=white)](docker-compose.yml)
[![React 18](https://img.shields.io/badge/React-18-0b1f3a?style=flat-square&logo=react&logoColor=white)](frontend/package.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-475569?style=flat-square)](LICENSE)

[Overview](#project-overview) · [Dashboard Showcase](#dashboard-showcase) · [Architecture](#architecture) · [Recovery Workflow](#automated-recovery-workflow) · [Failure Lab](#failure-simulation) · [Observability](#monitoring-and-observability) · [CI/CD](#cicd-and-devops) · [Results](#reliability-results-and-testing) · [Setup](#installation-and-deployment)

---

![UrbanBank System Architecture and Runtime Topology](docs/screenshots/architecture/system-architecture.png)

*UrbanBank runtime topology verified against `docker-compose.yml`, `backend/app/`, `monitoring/`, `jenkins/`, `.github/workflows/ci.yml`, and `k8s/`.*

</div>

---

## Project Overview

Unplanned server downtime in retail banking disrupts ATM gateways, core banking APIs, payment switches, and branch connectivity simultaneously. Slow manual triage prolongs outages, obscures root cause, and risks premature closure of incidents before underlying faults are actually cleared.

**UrbanBank** addresses this as an end-to-end Site Reliability Engineering demonstration platform built around a strict operational loop:

> **Observe → Detect → Investigate → Respond → Recover → Verify → Learn**

Rather than issuing blind restart commands or declaring success immediately after an action returns, UrbanBank queues recovery runbooks through PostgreSQL row locking, executes allowlisted adapter steps, takes a **fresh post-recovery health probe**, and evaluates every enabled alert rule before marking an incident resolved.

### Scope & Transparency

> [!NOTE]
> UrbanBank is an **academic B.Tech engineering demonstration**, not a certified production banking platform. Branch servers are deterministic simulated agents (`agent_type = "simulated"`). The API, background worker, PostgreSQL database, Prometheus, Grafana, and nginx frontend are real services.

| Capability | Status | Implementation Detail |
|---|---|---|
| Branch & server monitoring | Implemented (simulated fleet) | 12 branches, 54 servers driven by `generator.py` (CRC32-seeded pure function) |
| API, incidents & recovery engine | Implemented | Modular FastAPI monolith + dedicated `python -m app.worker` process |
| PostgreSQL 16 & Alembic | Implemented | Async SQLAlchemy, raw + hourly rollups, `0001_initial_schema.py`, idempotent seed |
| Post-recovery verification | Implemented | Fresh health probe evaluated against all 12 enabled alert rules |
| Prometheus & Grafana stack | Implemented (Compose) | `/metrics` on API & worker, `postgres-exporter`, 6 alert rules, 3 Grafana dashboards |
| CI/CD automation | Implemented | GitHub Actions (`ci.yml`) + declarative `Jenkinsfile` with JCasC (`--profile ci`) |
| Kubernetes manifests | Implemented (local demo) | Kustomize base + single-node `overlays/local` (not highly available) |
| Real branch-agent integration | Not implemented | `AllowlistedHttpAdapter` exists behind config flag (disabled by default) |
| Shell-command recovery | Excluded by design | No adapter executes arbitrary shell commands |
| Production banking certification | Not claimed | Demonstration environment only |

---

## Dashboard Showcase

All screenshots below were captured directly from the live UrbanBank console (React 18 + Vite frontend talking to the running FastAPI backend and monitoring worker against a seeded 12-branch, 54-server database).

### Operations Overview — Healthy vs. Active Outage

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/dashboard/operations-overview.png" alt="Operations overview with all 54 servers healthy" />
      <p align="center"><strong>Healthy fleet overview</strong> — 54/54 servers healthy, 99.89% 24h sample-weighted availability, live worker status.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/dashboard/operations-overview-active-incident.png" alt="Operations overview during active critical incident INC-00031" />
      <p align="center"><strong>Active outage state</strong> — Real-time banner, impacted branch highlight (<code>AMD-NAV</code>), and firing alert feed for <code>INC-00031</code>.</p>
    </td>
  </tr>
</table>

### Server & Branch Inventory

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/dashboard/infrastructure-inventory.png" alt="Server inventory table showing 54 simulated servers" />
      <p align="center"><strong>Server inventory</strong> — Searchable fleet across roles (<code>atm-gateway</code>, <code>core-banking</code>, <code>database</code>, <code>network-edge</code>).</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/dashboard/server-detail.png" alt="Server detail view with live resource charts" />
      <p align="center"><strong>Server telemetry detail</strong> — Live Recharts CPU, memory, disk, and latency plots clearly labelled <em>Simulated agent · raw samples</em>.</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/dashboard/branch-directory.png" alt="Branch directory listing 12 banking branches" />
      <p align="center"><strong>Branch directory</strong> — 12 branches across datacenter, hub, and branch tiers with server counts and 24h availability.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/dashboard/branch-detail.png" alt="Branch detail view for MUM-DC1 datacenter" />
      <p align="center"><strong>Branch detail (<code>MUM-DC1</code>)</strong> — Mumbai Head Office Data Centre hosting 7 servers across core, DB, payments, auth, and edge roles.</p>
    </td>
  </tr>
</table>

### Incidents & Alert Management

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/incidents/incidents-list.png" alt="Incidents workspace showing open critical incident INC-00031" />
      <p align="center"><strong>Incident workspace</strong> — Filter by status, severity, category, branch, assignee, or reference (<code>INC-00031</code>).</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/incidents/alerts-management.png" alt="Alert management view showing deduplicated firing alerts" />
      <p align="center"><strong>Alert management</strong> — Deduplicated alerts per rule/server (repeated breaches increment sample count instead of flooding).</p>
    </td>
  </tr>
</table>

### Incident Detail & Analytics

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/incidents/incident-detail-timeline.png" alt="Incident detail view with evidence chart and lifecycle timeline" />
      <p align="center"><strong>Incident detail &amp; evidence</strong> — Lifecycle stepper, trigger snapshot, Recharts detection marker, and simulation provenance.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/dashboard/analytics-kpis.png" alt="Reliability analytics KPIs with provenance banner" />
      <p align="center"><strong>Reliability analytics</strong> — Sample-weighted availability, MTTD, MTTR, and recovery rates with an explicit seed-vs-runtime provenance banner.</p>
    </td>
  </tr>
</table>

### Authentication & Operational Governance

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/dashboard/login.png" alt="UrbanBank console sign-in screen" />
      <p align="center"><strong>Sign-in portal</strong> — JWT issued in an <code>httpOnly</code> <code>SameSite=Strict</code> cookie with CSRF header enforcement.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/testing/audit-activity.png" alt="Append-only operational audit trail" />
      <p align="center"><strong>Operational audit trail</strong> — Append-only record of operator actions and automated recovery decisions with entity references.</p>
    </td>
  </tr>
</table>

<details>
<summary><strong>View Settings &amp; RBAC screenshot</strong></summary>
<br />
<img src="docs/screenshots/testing/settings-rbac.png" alt="Platform settings and RBAC configuration page" />
</details>

---

## Architecture

UrbanBank uses a **modular monolith** backend packaged into one container image and executed as two distinct processes (`api` and `worker`), avoiding unnecessary infrastructure such as Redis, Celery, or Kafka.

| Component | Runtime Role | Scaling & Concurrency |
|---|---|---|
| `frontend` | Unprivileged nginx serving the React 18 SPA and proxying `/api` to `api:8000` | Stateless; horizontal |
| `api` | FastAPI HTTP API under `/api/v1` with auth, RBAC, validation, and `/metrics`; runs zero background jobs | Stateless; horizontal |
| `worker` | Monitoring cycle (collect → evaluate → alert → incident), recovery execution queue, retention | Active/standby via `pg_try_advisory_lock(7340001)` |
| `migrate` | One-shot init container running `alembic upgrade head && python -m app.seed` | Single execution |
| `postgres` | PostgreSQL 16.4 Alpine system of record (`metric_samples`, `metric_hourly`, incidents, runbooks, audit) | Persistent volume `pgdata` |
| `postgres-exporter` | Exposes `pg_stat_*` database health metrics on `:9187` | Single exporter |
| `prometheus` | Scrapes `api:8000/metrics`, `worker:9100/metrics`, and `postgres-exporter:9187` every 15s (15d TSDB) | Single TSDB |
| `grafana` | Pre-provisioned read-only dashboards (38 total panels across 3 JSON boards) on `:3001` | Provisioned from code |
| `jenkins` | Optional CI/CD profile (`docker compose --profile ci up -d jenkins`) on `:8081` | Opt-in profile |

```mermaid
flowchart LR
    Operator["Operator Browser"] -->|"HTTP :8080"| Nginx["frontend (nginx + React 18 SPA)"]
    Nginx -->|"/api/v1/*"| API["api (FastAPI, stateless)"]
    API -->|"SQLAlchemy Async"| PG[("PostgreSQL 16.4")]
    Worker["worker (python -m app.worker)"] -->|"Advisory Lock + SKIP LOCKED"| PG
    Prom["Prometheus :9090"] -->|"/metrics"| API
    Prom -->|":9100/metrics"| Worker
    Prom -->|":9187"| Exp["postgres-exporter"]
    Graf["Grafana :3001"] -->|"PromQL"| Prom
```

Further design rationale is documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md).

---

## Incident Lifecycle

Every incident follows an explicit state machine enforced server-side in [`backend/app/modules/incidents/service.py`](backend/app/modules/incidents/service.py):

![UrbanBank Incident Lifecycle and Automated Recovery Pipeline](docs/screenshots/architecture/incident-recovery-lifecycle.png)

* **State transitions:** `detected → acknowledged → investigating → recovery_in_progress → resolved → closed`.
* **Shortcuts & safeguards:** Direct recovery trigger is permitted from `detected` or `acknowledged` (or automatically when `recovery.auto_execute_enabled` is enabled). Resolved incidents may be reopened to `investigating`, which clears `resolved_at` and `resolved_by_recovery`.
* **Alert grouping:** Multiple firing alerts on the same server are linked to the server's active incident rather than creating duplicates; severity escalates automatically if a worse alert arrives.
* **Escalation invariant:** When a runbook exhausts `max_attempts`, `escalated = true` is set, the incident returns to `investigating`, an audit record is emitted, and the incident **never** resolves automatically.

---

## Automated Recovery Workflow

Verified directly against [`backend/app/modules/monitoring/engine.py`](backend/app/modules/monitoring/engine.py), [`backend/app/modules/recovery/engine.py`](backend/app/modules/recovery/engine.py), and [`backend/app/modules/recovery/adapters.py`](backend/app/modules/recovery/adapters.py):

1. **Fault detection:** The worker samples every server each cycle (`MONITOR_INTERVAL_SECONDS`, default `5s`) using deterministic `(server.seed, tick, active_fault)` evaluation.
2. **Alert rule evaluation:** 12 seeded threshold rules apply `consecutive_samples` checks and deduplicate active alerts by fingerprint (`{rule.key}:{server.id}`).
3. **Incident creation:** Firing alerts meeting `incidents.min_severity` open (or attach to) an incident on the server and record `onset_at` and `detected_at`.
4. **Runbook selection & authorization:** Operators trigger an applicable runbook (`restart-service`, `power-cycle`, `disk-cleanup`, `network-reset`, or `health-recheck`) gated by `recovery:execute` and `runbook.min_role`.
5. **Execution queue & PostgreSQL concurrency:** Queued executions enter `pending`. Worker instances claim due jobs atomically via:
   ```sql
   SELECT id FROM recovery_executions
   WHERE status = 'pending' AND queued_at <= now()
   ORDER BY queued_at, id
   LIMIT 1
   FOR UPDATE SKIP LOCKED
   ```
   A single leader executes monitoring cycles via `pg_try_advisory_lock(7340001)` (dialect-guarded so SQLite unit tests run cleanly without leader election). Up to `4` recoveries run concurrently via `asyncio.Semaphore(4)`, and `monitor.state_lock` serializes verification against the monitoring cycle.
6. **Adapter execution:** `SimulationAdapter` (default) mutates simulated fault state only. `AllowlistedHttpAdapter` (disabled by default) forwards only allowlisted action names to an operator-configured HTTPS endpoint. Per-step `asyncio.wait_for` enforces timeouts.
7. **Post-recovery verification probe:** After the final step, the worker runs a fresh health probe, persists it to `metric_samples` and `metric_hourly`, and evaluates **every enabled alert rule**.
8. **Resolution or retry/escalation:** Only when `probe.available` is true and zero rules breach does the incident transition to `resolved` (`resolved_by_recovery = true`). Failures schedule a backoff retry (`2s × attempt × sim_time_scale`) until `max_attempts` is exhausted, then escalate.

```mermaid
sequenceDiagram
    autonumber
    participant W as Worker (Leader)
    participant DB as PostgreSQL 16
    participant A as Recovery Adapter
    participant Op as Operator / API

    W->>DB: Sample simulated fleet & evaluate 12 rules
    W->>DB: Deduplicate alert & open Incident (detected)
    Op->>DB: POST /api/v1/incidents/{id}/recovery (status=pending)
    W->>DB: Claim job (FOR UPDATE SKIP LOCKED)
    W->>A: Execute allowlisted runbook steps
    A-->>W: Step outcomes
    W->>A: Take fresh post-recovery health probe
    W->>DB: Evaluate all enabled alert rules
    alt Probe available & 0 rules breached
        W->>DB: Mark incident resolved (resolved_by_recovery=true)
    else Verification failed & attempts < max_attempts
        W->>DB: Schedule backoff retry
    else Retries exhausted
        W->>DB: Set escalated=true, return to investigating
    end
```

### Recovery in Action — Execution, Verified Success & Safe Escalation

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/recovery/recovery-execution.png" alt="Recovery operations execution queue showing running runbook" />
      <p align="center"><strong>Execution queue</strong> — Live <code>Running</code> recovery execution (<code>INC-00031</code>) alongside historical attempts and retry counts.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/recovery/recovery-history.png" alt="Recovery execution history after all 6 controlled runs" />
      <p align="center"><strong>Completed execution history</strong> — Verified passes across <code>restart-service</code>, <code>disk-cleanup</code>, and <code>network-reset</code> plus 3× failed retries on the unrecoverable control.</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/recovery/recovery-verified.png" alt="Incident INC-00031 resolved after post-recovery verification passed all 12 rules" />
      <p align="center"><strong>Verified recovery (<code>INC-00031</code>)</strong> — All 3 steps completed and post-recovery verification passed <strong>12/12 enabled rules</strong> before transitioning to <code>Resolved</code>.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/recovery/recovery-escalated.png" alt="Incident INC-00036 escalated after 3 failed verification attempts" />
      <p align="center"><strong>Safe escalation (<code>INC-00036</code>)</strong> — Unrecoverable fault exhausted 3/3 attempts; verification failed each time, leaving the incident open in <code>Investigating</code>.</p>
    </td>
  </tr>
</table>

---

## Failure Simulation

The **Failure Lab** injects deterministic faults exclusively into simulated branch agents (`agent_type = "simulated"`). No host process, container, or real network interface is ever disrupted.

![UrbanBank Failure Lab with active simulated fault on amd-nav-atm-01](docs/screenshots/recovery/failure-lab.png)

Seven reproducible fault scenarios are implemented in [`backend/app/modules/monitoring/generator.py`](backend/app/modules/monitoring/generator.py):

| Scenario | Signals Affected | Recovery Behavior Modes | Mapped Runbook |
|---|---|---|---|
| `server_crash` | Heartbeat, service, health check lost; null metrics | `recoverable` / `unrecoverable` / `timeout` | `power-cycle` |
| `service_unavailable` | `service_up = false`, `health_check_ok = false` | `recoverable` / `unrecoverable` / `timeout` | `restart-service` |
| `cpu_saturation` | `cpu_percent` 92–99.3%, elevated latency | `recoverable` / `unrecoverable` / `timeout` | `restart-service` |
| `memory_exhaustion` | `memory_percent` 93.5–99.2% | `recoverable` / `unrecoverable` / `timeout` | `restart-service` |
| `disk_critical` | `disk_percent` 91–98.6% | `recoverable` / `unrecoverable` / `timeout` | `disk-cleanup` |
| `network_failure` | `packet_loss_percent` 30–100%, latency 540–1100 ms | `recoverable` / `unrecoverable` / `timeout` | `network-reset` |
| `health_check_timeout` | `latency_ms` 1500–5000 ms, `health_check_ok = false` | `recoverable` / `unrecoverable` / `timeout` | `restart-service` / `health-recheck` |

**Verified end-to-end trace (`INC-00031`):**
Injected `service_unavailable` (`critical`, `recoverable`) on `amd-nav-atm-01` → worker opened `INC-00031` after **1.47s** (`service_down` + `health_check_failed` grouped) → operator acknowledged and triggered `restart-service` → adapter ran `check_connectivity` → `restart_service` → `retry_health_check` → fresh probe passed **12/12 rules** → incident resolved automatically and server returned to `healthy`.

---

## Monitoring and Observability

![Live Prometheus worker exposition metrics, provisioned Grafana dashboards, and alert rules](docs/screenshots/monitoring/observability-summary.png)

* **Metrics exposition:** The FastAPI process exposes HTTP request count and latency histograms via `prometheus-fastapi-instrumentator` on `/metrics`. The worker exposes domain metrics on `:9100/metrics` (`urbanbank_servers`, `urbanbank_fleet_available_ratio`, `urbanbank_alerts_firing`, `urbanbank_incidents_open`, `urbanbank_detection_latency_seconds`, `urbanbank_recovery_duration_seconds`, `urbanbank_recovery_escalations_total`, `urbanbank_monitoring_cycle_seconds`, and `urbanbank_worker_leader`).
* **Provisioned Grafana dashboards (`monitoring/grafana/build_dashboards.py`):**
  * `urbanbank-fleet.json` — 17 panels (fleet state, alerts, TTD p50/p95, recovery outcomes, worker leadership & cycle p95).
  * `urbanbank-api.json` — 13 panels (RPS, 5xx ratio, latency quantiles, RSS memory, CPU seconds/s).
  * `urbanbank-postgres.json` — 8 panels (`pg_up`, active connections, DB size, cache hit ratio, transactions/s, deadlocks).
* **Alert rules (`monitoring/prometheus/rules/urbanbank-alerts.yml`):** 3 HTTP recording rules (`urbanbank:http_requests:rate5m`, `urbanbank:http_errors:ratio5m`, `urbanbank:http_latency:p95_5m`) and 6 platform alert rules (`UrbanBankApiUnavailable`, `UrbanBankWorkerUnavailable`, `UrbanBankApiErrorBudgetBurn`, `UrbanBankMonitoringCycleSlow`, `UrbanBankRecoveryEscalated`, `UrbanBankRecoveryFailureRatio`).

> [!IMPORTANT]
> **Environment honesty note:** Docker Engine is not installed in the Ubuntu workspace used to generate this documentation, so live Grafana/Prometheus container UI screenshots were not mocked or fabricated. The image above displays **real live `/metrics` exposition output** captured directly from the running Python worker alongside the provisioned repository definitions.

---

## CI/CD and DevOps

![Verified GitHub Actions CI run #52550304802 alongside Jenkinsfile stage definitions](docs/screenshots/cicd/ci-pipeline-status.png)

### GitHub Actions (`.github/workflows/ci.yml`)
Verified against run [`#52550304802`](https://github.com/YashDevrukhakar14/UrbanBank-Automated-Server-Recovery-System/actions/runs/52550304802) on commit `0afdde8` (`main`, `2m 29s`):
* **`backend`** — **PASS**: Python 3.11, Ruff lint, pytest + coverage.
* **`frontend`** — **PASS**: Node 22, ESLint, TypeScript check, Vitest unit tests, Vite production build.
* **`compose-smoke`** — **PARTIAL (Step 10 failed)**:
  * Steps 1–9 **PASS**: ephemeral `.env`, `docker compose config --quiet`, `promtool check rules`, `kubectl kustomize k8s/overlays/local`, 8-container Compose startup, `healthcheck.py`, and `smoke_test.py` (artifact uploaded: `urbanbank-reliability-smoke`).
  * Step 10 **FAIL (historically)**: `Validate backup and restoration` (`scripts/backup.sh` / `scripts/restore.sh`) exited with code `126` due to missing executable permissions (`100644`); fixed with `+x` permissions and `sh` invocation in `.github/workflows/ci.yml`.

### Jenkins (`Jenkinsfile` & `jenkins/casc.yaml`)
Opt-in profile (`docker compose --profile ci up -d jenkins`, port `8081`) running containerized toolchains with 12 declarative stages: environment & secret scan, backend Ruff/pytest + JUnit/Cobertura, PostgreSQL migration integration (`upgrade → downgrade → upgrade`), frontend lint/test/build, parallel `pip-audit --strict` and `npm audit --omit=dev --audit-level=high`, SHA-tagged Docker image builds, Trivy `CRITICAL` image scan, ephemeral Compose deployment validation, end-to-end `smoke_test.py`, optional Playwright E2E (`RUN_E2E`), and optional Kubernetes rollout with automatic `rollout undo` (`DEPLOY_TARGET=kubernetes`).

---

## Reliability Results and Testing

![Measured controlled fault experiments, CI smoke artifact, and QA suite results](docs/screenshots/testing/reliability-results.png)

### Measured Controlled Experiments (Simulated Branch Agents)

Raw JSON datasets are committed for reproducibility:
* [`docs/results/controlled-experiments-local.json`](docs/results/controlled-experiments-local.json) — 6 live runs executed against local FastAPI + monitoring worker (SQLite dev, `MONITOR_INTERVAL_SECONDS=2.0`, `SIM_TIME_SCALE=0.3`).
* [`docs/results/ci-smoke-run-52550304802.json`](docs/results/ci-smoke-run-52550304802.json) — verbatim artifact from GitHub Actions run `#52550304802` (8-container Compose stack, PostgreSQL 16, `SIM_TIME_SCALE=1.0`).

| Run / Source | Scenario | Target | Behavior | Outcome | TTD (s) | TTR (s) | Attempts | Rules Verified |
|---|---|---|---|---|---:|---:|---:|---:|
| Local #1 (`INC-00031`) | `service_unavailable` | `amd-nav-atm-01` | `recoverable` | `resolved` | 1.47 | 20.32* | 1 | 12/12 |
| Local #2 (`INC-00032`) | `cpu_saturation` | `amd-nav-core-01` | `recoverable` | `resolved` | 3.51 | 2.34 | 1 | 12/12 |
| Local #3 (`INC-00033`) | `memory_exhaustion` | `amd-nav-db-01` | `recoverable` | `resolved` | 3.01 | 2.36 | 1 | 12/12 |
| Local #4 (`INC-00034`) | `disk_critical` | `blr-krm-core-01` | `recoverable` | `resolved` | 1.20 | 2.53 | 1 | 12/12 |
| Local #5 (`INC-00035`) | `network_failure` | `amd-nav-edge-01` | `recoverable` | `resolved` | 2.58 | 2.30 | 1 | 12/12 |
| Local #6 (`INC-00036`) | `service_unavailable` | `blr-krm-db-01` | `unrecoverable` | `investigating` (escalated) | 0.87 | — | 3 | 12/12 failed |
| CI `#52550304802` | `service_unavailable` | `amd-nav-atm-01` | `recoverable` | `resolved` | 0.063 | 6.974 | 1 | verified |

*\*Local Run #1 includes an intentional UI pause between detection and acknowledgment to capture live outage screenshots. Runs #2–#5 represent uninterrupted automated timing at `SIM_TIME_SCALE=0.3` (mean TTR = **2.38s**).*

**Summary metrics & interpretation:**
* **Recoverable verification success:** **5/5 (100%)** local + **1/1** in Compose CI (`service_unavailable`, PostgreSQL 16).
* **Safety negative control:** **1/1** unrecoverable fault exhausted all 3 retries, set `escalated = true`, emitted `recovery.escalated` in the audit trail, and stayed unresolved.
* **Mean TTD (local, n=6):** **2.11s** (range `0.87s`–`3.51s`, bounded by the `2.0s` polling interval and `consecutive_samples`).
* **Baseline worker cycle latency:** **26.43 ms** across 54 servers (well under the `5s` SLO warning threshold).
* **14-day seeded analytics baseline:** Shown in the UI (`99.89%` 24h / `99.959%` 7d sample-weighted availability) — clearly labelled as generated seed history, **not** production uptime.

### Local Verification & Test Results

| Check | Command | Result |
|---|---|---|
| Backend lint | `cd backend && ruff check .` | **PASS** — `All checks passed!` |
| Backend unit & API tests | `cd backend && pytest -q` | **PASS** — `66 passed` |
| Frontend lint | `cd frontend && npm run lint` | **PASS** — `0` errors, `0` warnings |
| Frontend typecheck | `cd frontend && npm run typecheck` | **PASS** — `tsc` clean |
| Frontend unit tests | `cd frontend && npm run test` | **PASS** — `17 passed` (2 test files) |
| Frontend production build | `cd frontend && npm run build` | **PASS** — Vite bundle built cleanly |
| Docker Compose / Kustomize / promtool | Verified in GH Actions `#52550304802` | **PASS** locally skipped (Docker/kubectl not installed on this host) |

See [docs/SLO_AND_ERROR_BUDGET.md](docs/SLO_AND_ERROR_BUDGET.md) and [docs/runbooks/RELIABILITY.md](docs/runbooks/RELIABILITY.md) for SLO definitions and operational procedures.

---

## API Reference

The FastAPI backend exposes `/api/v1/*` endpoints (with interactive OpenAPI docs at `/api/docs`). Key endpoints include:

| Endpoint | Purpose | Permission |
|---|---|---|
| `POST /api/v1/auth/login` | Issue `httpOnly` cookie + JWT | Public (rate-limited) |
| `GET /api/v1/health/live`, `/ready`, `/platform` | Liveness, DB readiness, process stats | Public / Authenticated |
| `GET /api/v1/dashboard/overview` | Fleet status, open incidents, worker health | Authenticated |
| `GET /api/v1/incidents`, `GET /api/v1/incidents/{ref}` | List & inspect incidents with timeline | Authenticated |
| `POST /api/v1/incidents/{ref}/recovery` | Queue allowlisted recovery runbook (`202`) | `recovery:execute` |
| `POST /api/v1/simulation/faults` | Inject simulated failure scenario | `simulation:run` |
| `GET /api/v1/analytics/reliability` | Availability, MTTD, MTTR, recovery KPIs | Authenticated |

Full endpoint catalog and RBAC matrix: [docs/API.md](docs/API.md).

---

## Security Engineering

Implemented security controls verified in source code:

* **JWT authentication:** HS256 short-lived tokens (`60 min` default TTL) with `typ = "access"` claim validation ([`backend/app/core/security.py`](backend/app/core/security.py)).
* **httpOnly cookies + Bearer support:** `ub_session` cookie set `httpOnly`, `SameSite=Strict` (plus optional `COOKIE_SECURE=true` behind HTTPS); no tokens stored in `localStorage`.
* **CSRF mitigation:** Mutating cookie-authenticated requests require the `X-Requested-With: urbanbank` header.
* **Password hashing:** `bcrypt` (default 12 rounds) with zero plaintext logging; `app.seed` never logs generated demo passwords.
* **Role-Based Access Control (RBAC):** Server-side permission enforcement across 4 roles — `admin`, `engineer`, `responder`, and `observer` (UI visibility mirrors, never replaces, API authorization).
* **Login rate limiting & security headers:** Per-client rate limiting plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `X-Request-ID` correlation, and `Cache-Control: no-store` on `/api/*`.
* **Audit trail:** Append-only `audit_events` recording operator actions, automated openings, recoveries, and escalations.
* **Secret management & local binding:** `.env`, `secrets.env`, and dumps are gitignored; `Settings` rejects SQLite or short/default `SECRET_KEY` values outside dev/test; all Compose host ports bind strictly to `127.0.0.1`.
* **No shell execution:** Recovery adapters use strict action allowlists and never invoke shell commands.

---

## Technology Stack

Verified directly against `backend/pyproject.toml`, `backend/requirements*.txt`, `frontend/package.json`, `docker-compose.yml`, and CI manifests:

| Layer | Technologies |
|---|---|
| Backend | Python 3.11 (tested locally on 3.14.4 too), FastAPI, SQLAlchemy (async), Alembic, Pydantic v2, PyJWT, bcrypt, `prometheus-client`, `prometheus-fastapi-instrumentator` |
| Database | PostgreSQL 16.4 Alpine (`asyncpg`); SQLite (`aiosqlite`) for local dev and unit tests |
| Frontend | React 18, TypeScript 5.9, Vite 5.4, Tailwind CSS 3.4, TanStack Query 5, Recharts 2.15, Radix UI, React Router 6, Lucide icons, self-hosted Inter & JetBrains Mono |
| Observability | Prometheus v2.54.1, Grafana 11.2.2, `postgres-exporter` v0.15.0 |
| Infrastructure & CI/CD | Docker, Docker Compose, unprivileged nginx, Jenkins (JCasC), GitHub Actions, Kubernetes / Kustomize |
| Testing & QA | pytest, `pytest-cov`, Ruff, ESLint, Vitest, Testing Library, Playwright, Trivy, `pip-audit`, `npm audit` |

---

## Installation and Deployment

### 1. Docker Compose (Recommended)

```bash
# 1. Generate .env with random local credentials (gitignored)
python3 scripts/init_env.py

# 2. Start the full application and observability stack
docker compose up -d --build

# 3. Wait for and verify health checks
python3 scripts/healthcheck.py --wait 180
```

Local endpoints (bound to `127.0.0.1`):
* **Web console:** `http://127.0.0.1:8080`
* **Prometheus:** `http://127.0.0.1:9090`
* **Grafana:** `http://127.0.0.1:3001`
* **Jenkins (opt-in CI profile):** `docker compose --profile ci up -d jenkins` → `http://127.0.0.1:8081`

Demo accounts (password set to `DEMO_USER_PASSWORD` in your local `.env`):
`admin@urbanbank.demo`, `engineer@urbanbank.demo`, `responder@urbanbank.demo`, `observer@urbanbank.demo`.

### 2. Local Development (Backend + Frontend)

```bash
# Terminal 1 — Backend API (SQLite default)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export DEMO_USER_PASSWORD="change-me-local-only"
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Monitoring & recovery worker
cd backend && source .venv/bin/activate
python -m app.worker

# Terminal 3 — Frontend console (proxies /api to :8000)
cd frontend && npm ci && npm run dev
```

For Compose with exposed API (`:8000`) and PostgreSQL (`:5432`) ports:
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

### 3. Smoke Testing & Kubernetes Local Overlay

```bash
# Run automated fault → detection → recovery → verification smoke test
DEMO_USER_PASSWORD="$(grep '^DEMO_USER_PASSWORD=' .env | cut -d= -f2-)" \
  python3 scripts/smoke_test.py --report reports/reliability-smoke.json

# Render local single-node Kubernetes manifests
cp k8s/overlays/local/secrets.env.example k8s/overlays/local/secrets.env
kubectl kustomize k8s/overlays/local
```

### 4. Stop Stack

```bash
docker compose --profile ci down
```

---

## Project Structure

```text
.
├── .github/workflows/ci.yml       # GitHub Actions CI (backend, frontend, compose-smoke)
├── backend/
│   ├── alembic/                   # Async Alembic migrations (0001_initial_schema.py)
│   ├── app/
│   │   ├── core/                  # Config, JWT/bcrypt/RBAC, errors, logging, middleware, rate limit
│   │   ├── db/                    # Async SQLAlchemy engine, session, base
│   │   ├── models/                # ORM models & enums
│   │   ├── modules/               # 12 bounded modules (alerts, analytics, audit, auth, dashboard,
│   │   │                          # health, incidents, inventory, monitoring, recovery, settings, simulation)
│   │   ├── observability/         # Shared Prometheus counters, gauges, and histograms
│   │   ├── main.py                # FastAPI app factory & /metrics instrumentation
│   │   ├── worker.py              # Leader-elected monitoring & recovery worker process
│   │   └── seed.py                # Idempotent reference data, demo users & deterministic history
│   └── tests/                     # 62 pytest tests (92% coverage)
├── docs/
│   ├── ARCHITECTURE.md            # System topology & module boundaries
│   ├── TECHNICAL_DECISIONS.md     # Architecture decision records (ADRs)
│   ├── SLO_AND_ERROR_BUDGET.md    # SLI/SLO baseline definitions
│   ├── runbooks/RELIABILITY.md    # Triage, recovery, backup & validation runbooks
│   ├── results/                   # Committed measured experiment JSON & CI smoke artifact
│   └── screenshots/               # Verified UI captures, architecture diagrams & results visuals
├── frontend/
│   ├── e2e/                       # Playwright end-to-end journeys
│   └── src/                       # React 18 console (pages, Recharts, Radix UI, auth, API client)
├── jenkins/                       # Jenkins Dockerfile, plugins list, and JCasC configuration
├── k8s/                           # Kustomize base manifests & single-node local overlay
├── monitoring/
│   ├── grafana/                   # Dashboard-as-code generator & 3 provisioned JSON dashboards
│   └── prometheus/                # Scrape config & 6 alert rules (urbanbank-alerts.yml)
├── reports/                       # Ephemeral local & CI report output directory (gitignored)
├── scripts/                       # Cross-platform env init, healthcheck, smoke, backup/restore scripts
├── docker-compose.yml             # Primary 8-service stack (+ optional "ci" profile for Jenkins)
├── docker-compose.dev.yml         # Local development port & logging overrides
├── Jenkinsfile                    # Declarative 12-stage CI/CD pipeline
├── LICENSE                        # MIT License
└── README.md
```

---

## Limitations and Future Enhancements

1. **Simulated branch agents:** Metrics and fault behaviors are generated deterministically by `generator.py`. Connecting real Linux/container hosts requires an authenticated agent implementing the `AllowlistedHttpAdapter` contract.
2. **Backup/restore CI re-verification:** The executable permission (`100755`) and `sh` invocation fix for `scripts/backup.sh` and `scripts/restore.sh` awaits live Docker verification on the next GitHub Actions run.
3. **Single-node Kubernetes demo:** `k8s/overlays/local` scales `api`, `worker`, and `frontend` to 1 replica and uses a local `secretGenerator`; it is not configured for multi-zone HA, TLS automation, or external secret managers.
4. **Live observability UI capture:** Prometheus/Grafana container UI screenshots remain pending on a Docker-enabled host.
5. **No production banking certification:** UrbanBank does not claim PCI-DSS, SOC 2, ISO 27001, or regulatory compliance.

---

## License and Author

Released under the [MIT License](LICENSE) — Copyright (c) 2026 Yash Devrukhakar.

**Author:** Yash Devrukhakar ([`YashDevrukhakar14`](https://github.com/YashDevrukhakar14)) · [`yash.devrukhakar23@spit.ac.in`](mailto:yash.devrukhakar23@spit.ac.in)

*Repository history includes legitimate prior upstream commits inherited from [`bhavik2258/UrbanBank_ServerCrashs-Devops_Solution`](https://github.com/bhavik2258/UrbanBank_ServerCrashs-Devops_Solution); original commit authorship is preserved unchanged.*

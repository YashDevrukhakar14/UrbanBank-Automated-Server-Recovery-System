# UrbanBank — Automated Server Recovery System

UrbanBank is a banking infrastructure reliability and automated incident-response platform built as a B.Tech mini project. It monitors branch servers, detects failures with configurable alert rules, tracks incidents through a full lifecycle, executes recovery runbooks, and verifies health probes before marking an incident resolved.

> **Note:** Branch servers are simulated agents driven by a deterministic telemetry generator. The platform's own services (API, worker, PostgreSQL, Prometheus, Grafana) are real containers monitored via Prometheus.

## Key Features

- **Server health monitoring** — Dedicated background worker (`python -m app.worker`) collects metrics, maintains raw samples and hourly rollups, and evaluates alert rules. Uses a PostgreSQL advisory lock so only one worker leads.
- **Incident management** — Lifecycle state machine (`detected` → `acknowledged` → `investigating` → `recovery_in_progress` → `resolved` → `closed`), timelines, notes, assignment, and escalation.
- **Alerts & fault simulation** — Configurable threshold rules, alert deduplication, and a Failure Lab to inject deterministic faults for testing detection and recovery end-to-end.
- **Verified automated recovery** — Runbooks queued via `SELECT ... FOR UPDATE SKIP LOCKED`, executed through a pluggable adapter, and verified with a fresh health probe.
- **Role-based access control** — JWT authentication (httpOnly `SameSite=Strict` cookie plus Bearer token for API clients), bcrypt password hashing, CSRF header guard, and four roles (`admin`, `engineer`, `responder`, `observer`).
- **Observability & CI/CD** — Prometheus metrics (`/metrics` on API and worker), pre-provisioned Grafana dashboards, GitHub Actions CI, Jenkins pipeline (`Jenkinsfile` + JCasC config), and a local Kubernetes Kustomize overlay (`k8s/`).
- **Web console** — React 18 + TypeScript + Vite dashboard served by unprivileged nginx, proxying `/api` to FastAPI.

## Architecture

```text
Browser ──(127.0.0.1:8080)──► frontend (nginx SPA) ──/api──► api (FastAPI)
                                                               │   ▲
                                                               ▼   │ SQL
                                                         postgres 16 ◄── worker (advisory lock)
Prometheus ──scrapes──► api:8000/metrics, worker:9100/metrics, postgres-exporter:9187
Grafana (127.0.0.1:3001) ──queries──► Prometheus (127.0.0.1:9090)
Jenkins (127.0.0.1:8081, optional "ci" profile) ──builds/tests/scans/deploys──
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md) for module boundaries, data model, and architecture decisions.

## Tech Stack

- **Backend:** Python 3.11, FastAPI, SQLAlchemy (async), Alembic, Pydantic v2, PyJWT, bcrypt
- **Database:** PostgreSQL 16 (SQLite via `aiosqlite` supported for local unit tests)
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts, Radix UI
- **Observability:** Prometheus, Grafana, `postgres-exporter`
- **DevOps & Testing:** Docker, Docker Compose, Jenkins, GitHub Actions, Kubernetes (Kustomize), pytest, Ruff, Vitest, Playwright

## Quick Start (Docker Compose)

1. **Generate `.env` with random local credentials** (never commit `.env`):
   ```bash
   python3 scripts/init_env.py
   ```
   (On Windows, use `python scripts/init_env.py`.)

2. **Start the full stack:**
   ```bash
   docker compose up -d --build
   ```

3. **Verify service health:**
   ```bash
   python3 scripts/healthcheck.py --wait 180
   ```

4. **Open locally** (all published ports are bound to `127.0.0.1`):
   - **Web console:** `http://127.0.0.1:8080`
   - **Prometheus:** `http://127.0.0.1:9090`
   - **Grafana:** `http://127.0.0.1:3001`
   - **Jenkins (optional CI profile):** `docker compose --profile ci up -d jenkins` → `http://127.0.0.1:8081`

Demo accounts created by the seed script use the `DEMO_USER_PASSWORD` value stored in your local `.env`:
`admin@urbanbank.demo`, `engineer@urbanbank.demo`, `responder@urbanbank.demo`, `observer@urbanbank.demo`.

To stop the stack while keeping database volumes:
```bash
docker compose --profile ci down
```

## Manual Development Setup

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```
Run the monitoring worker in a second terminal:
```bash
python -m app.worker
```

### Frontend
```bash
cd frontend
npm ci
npm run dev
```

### Development Compose override
Publishes API (`127.0.0.1:8000`) and PostgreSQL (`127.0.0.1:5432`) for local tools with human-readable logs:
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

## Running Tests & Checks

```bash
# Backend lint & tests (uses in-memory SQLite)
cd backend && ruff check . && pytest -q --cov

# Frontend lint, typecheck, unit tests & build
cd frontend && npm run lint && npm run typecheck && npm run test && npm run build

# Validate Compose configuration
docker compose config --quiet

# Render Kubernetes local overlay
kubectl kustomize k8s/overlays/local
```

## Environment Variables

Copy `.env.example` to `.env` (or run `scripts/init_env.py`). Never commit real values.

| Variable | Purpose |
|---|---|
| `IMAGE_REGISTRY`, `IMAGE_TAG` | Container image repository prefix and tag |
| `APP_ENV`, `LOG_LEVEL`, `LOG_JSON` | Runtime environment (`development` / `production`) and logging |
| `SECRET_KEY` | JWT signing key (must be 32+ random characters outside dev/test) |
| `DEMO_USER_PASSWORD` | Password assigned to seeded demo accounts |
| `SEED_HISTORY_DAYS` | Number of days of synthetic incident history seeded on first start |
| `CORS_ORIGINS`, `COOKIE_SECURE` | Allowed frontend origins and HTTPS-only cookie flag |
| `MONITOR_INTERVAL_SECONDS`, `SIM_TIME_SCALE` | Worker polling interval and simulated runbook timing factor |
| `RAW_RETENTION_DAYS`, `HOURLY_RETENTION_DAYS` | Metric sample and hourly rollup retention periods |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | PostgreSQL database name and credentials |
| `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | Grafana admin credentials |
| `JENKINS_ADMIN_PASSWORD` | Jenkins admin password (used with `--profile ci`) |
| `FRONTEND_PORT`, `PROMETHEUS_PORT`, `GRAFANA_PORT`, `JENKINS_PORT` | Host ports bound to `127.0.0.1` |

## API Overview

Interactive OpenAPI docs are available at `/api/docs` when running the API directly (or via `docker-compose.dev.yml` at `http://127.0.0.1:8000/api/docs`). All routes live under `/api/v1`:

- `GET /api/v1/health/live`, `GET /api/v1/health/ready`, `GET /api/v1/health/platform` — Health checks and real process stats
- `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` — Authentication and session management
- `/api/v1/dashboard` — Overview KPIs and operational summary
- `/api/v1/branches`, `/api/v1/servers` — Inventory and metric history
- `/api/v1/alerts`, `/api/v1/alert-rules` — Alert rules CRUD and alert acknowledgment
- `/api/v1/incidents` — Incident lifecycle, timeline events, notes, assignment
- `/api/v1/recovery` — Runbooks and recovery executions
- `/api/v1/simulation` — Deterministic fault injection
- `/api/v1/analytics` — Availability, MTTD, and MTTR metrics
- `/api/v1/audit`, `/api/v1/settings` — Audit trail and monitoring settings
- `GET /metrics` — Prometheus exposition endpoint

## CI/CD & Kubernetes

- **GitHub Actions (`.github/workflows/ci.yml`):** runs Ruff + pytest, ESLint + TypeScript + Vitest + Vite build, and an ephemeral Compose health/smoke test on every push and PR to `main`.
- **Jenkins (`Jenkinsfile` & `jenkins/`):** runs environment validation, backend lint/tests, PostgreSQL migration integration check, frontend lint/tests/build, dependency audits (`pip-audit`, `npm audit`), container builds, Trivy image scan, ephemeral Compose smoke tests, optional Playwright E2E, and optional Kubernetes deployment. All credentials are injected via environment/Jenkins credentials — nothing is hardcoded.
- **Kubernetes (`k8s/`):** Kustomize base manifests plus a single-node `local` overlay. Copy `k8s/overlays/local/secrets.env.example` to `k8s/overlays/local/secrets.env` (gitignored) before applying.

## Project Structure

```text
.
├── .github/workflows/ci.yml   # GitHub Actions CI pipeline
├── backend/                   # FastAPI API, worker, Alembic migrations, pytest suite
├── docs/                      # Architecture and technical decision records
├── frontend/                  # React + Vite console, Vitest and Playwright tests
├── jenkins/                   # Jenkins Dockerfile, plugins, JCasC configuration
├── k8s/                       # Kustomize base manifests and local overlay
├── monitoring/                # Prometheus config/rules and Grafana dashboards
├── scripts/                   # Cross-platform setup, health, smoke, backup scripts
├── .env.example               # Environment variable template (placeholders only)
├── .dockerignore
├── .gitignore
├── docker-compose.yml         # Core stack (+ optional "ci" profile for Jenkins)
├── docker-compose.dev.yml     # Local development port/log overrides
├── Jenkinsfile                # Declarative CI/CD pipeline
├── LICENSE                    # MIT License
├── Makefile                   # Convenience targets (Linux/macOS/WSL)
└── README.md
```

## License

Released under the [MIT License](LICENSE) — Copyright (c) 2026 Yash Devrukhakar.

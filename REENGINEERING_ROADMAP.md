# UrbanBank 2.0 — Reengineering Roadmap

This document records the audit of the original repository (baseline commit
`fa10839`) and the plan used to rebuild it. It is kept up to date as phases
complete; the status column reflects what has actually been verified, not
what was intended.

## 1. Audit of the original repository

Everything below was verified by reading the source, not the old docs.

### What worked

| Area | Finding |
|---|---|
| Backend boot | FastAPI app starts, creates tables via `create_all`, seeds data. |
| Branch snapshot query | `GET /branches` uses a correlated subquery for the latest metric — a reasonable pattern. |
| Prometheus | `prometheus-fastapi-instrumentator` exposes HTTP metrics at `/metrics`. |
| Compose | `db` has a health check and `backend` waits on it. |
| Frontend | Vite + React + TS + Tailwind + TanStack Query builds. |

### What was partially working

| Area | Finding |
|---|---|
| Alert dedup | Metric alerts were deduplicated per type, but `service_down` alerts were not. |
| Incidents | Only two states (open / resolved). No acknowledgement, assignment, notes or timeline. |
| Grafana | Dashboard JSON provisioned, but panels referenced metrics that drift (gauge inc/dec without a source of truth). |
| Kubernetes | Manifests exist but reference `:latest` images loaded into minikube by hand. |
| Ansible | Playbooks wrap `kubectl`/`helm` for minikube only; `inventory.ini` hardcodes 127.0.0.1. |

### What was broken

| Area | Finding |
|---|---|
| Recovery | `heal_branch()` writes *new random healthy metrics* and resolves every alert. Nothing is restarted and nothing is verified — the recovery is fabricated. |
| Auto-heal | A scheduler job heals any `critical` branch every 60 s, so a simulated failure disappears before anyone can investigate it. |
| Dashboard KPIs | `/dashboard/bank-ops-kpis` invents "transaction success rate", "p95 transfer latency" and "replication lag" from arbitrary formulas over CPU/RAM. These are not measurements. |
| Authentication | None on the backend. The frontend checks hardcoded passwords (`admin123`) in `src/lib/auth.ts`; every API endpoint — including failure simulation — is anonymous. |
| CI | GitHub Actions swallows lint/test failures with `|| echo`. It probes `/api/health`, which does not exist on the backend port. Jenkins treats "no tests collected" as success (`pytest || test $? -eq 5`). |
| Tests | No backend tests. One placeholder frontend test (`expect(true).toBe(true)`). |

### Performance bottlenecks

* `Branch.metrics/alerts/incidents` use `lazy="selectin"`: every branch load pulls **all** historical metrics, alerts and incidents for that branch into memory.
* `/dashboard/bank-ops-kpis` loads 5,000 metric rows into Python to find the latest per branch.
* The seed creates ~400 branches across 30 banks with `random` (non-reproducible) data.
* No retention: `metrics` grows by one row per branch every 2 minutes forever.
* The scheduler runs inside the API process — running `uvicorn --workers 4` would run every job four times.

### Security problems

* Hardcoded credentials in `docker-compose.yml` (`postgres/postgres`, Grafana `admin/admin`), `k8s/secret.yaml` (base64 password committed), `ansible/group_vars/all.yml` (`admin123`).
* Containers run as root; backend image ships `gcc` and copies `.env` into the image (`COPY . .`).
* Postgres (5432) and the exporter (9187) published on the host.
* CORS `allow_methods=["*"]`, `allow_headers=["*"]` with credentials.
* Floating `:latest` image tags everywhere.

### Unnecessary complexity / clutter

* 14 overlapping top-level markdown "reports" (`FINAL_DELIVERY_REPORT.md`, `COMPLETION_SUMMARY.md`, …) that contradict each other and the code.
* Three compose files; two Jenkins compose variants.
* ~45 unused shadcn components, both `bun.lock` and `package-lock.json`.
* `update_seed.py`, `start-dev.sh`, a 350-line `.bat` script.

## 2. Target

See [ARCHITECTURE.md](ARCHITECTURE.md) and [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md).

## 3. Files replaced completely

| Original | Replacement |
|---|---|
| `Backend/*.py`, `Backend/routers/*` | `backend/app/**` modular package, Alembic migrations, tests |
| `Frontend/src/**` | `frontend/src/**` new design system and pages |
| `docker-compose*.yml` (3 files) | `docker-compose.yml` + `docker-compose.dev.yml` with a `ci` profile for Jenkins |
| `Jenkinsfile` | Rewritten declarative pipeline with real gates |
| `.github/workflows/ci.yml` | Rewritten without failure swallowing |
| `prometheus/`, `grafana/` | `monitoring/prometheus`, `monitoring/grafana` with recording/alert rules and 3 dashboards |
| `k8s/*.yaml` | `k8s/base` + `k8s/overlays/local` (kustomize) |
| `ansible/*.yml` | Role-based `ansible/` with inventories |
| 14 root markdown files | `README.md`, `QUICK_START.md`, `docs/*` |

## 4. Phases and status

| Phase | Scope | Status |
|---|---|---|
| 1 | Audit, architecture, roadmap | Done |
| 2 | Backend + database (modules, migrations, auth, tests) | See CHANGELOG |
| 3 | Frontend reconstruction | See CHANGELOG |
| 4 | Monitoring worker, simulation, alerts, incidents, recovery | See CHANGELOG |
| 5 | Docker, Compose, Jenkins, Prometheus, Grafana, K8s, Ansible | See CHANGELOG |
| 6 | Security hardening, benchmarks, backups | See CHANGELOG |
| 7 | End-to-end validation | See `docs/TESTING.md` |
| 8 | Documentation | See `docs/` |

The CHANGELOG and `docs/TESTING.md` are the source of truth for what was
verified, and in which environment.

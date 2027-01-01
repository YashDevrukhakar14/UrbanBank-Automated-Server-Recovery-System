# UrbanBank API Reference

Base prefix: `/api/v1` (interactive OpenAPI docs at `/api/docs`, schema at `/api/openapi.json` when running locally).

## Authentication & CSRF

- **Login (`POST /api/v1/auth/login`)**: Validates credentials against `bcrypt` hashes, sets an `httpOnly`, `SameSite=Strict` cookie (`ub_session`), and returns an HS256 JWT (`typ: "access"`, default TTL `60` minutes) for API/script clients.
- **CSRF protection**: Mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) authenticated via the `ub_session` cookie must include `X-Requested-With: urbanbank`.
- **Bearer auth**: Automated clients (such as `scripts/smoke_test.py`) may send `Authorization: Bearer <token>`.

## Role-Based Access Control (RBAC)

Enforced server-side in [`backend/app/core/security.py`](../backend/app/core/security.py):

| Role | Label | Permissions |
|---|---|---|
| `observer` | Read-only Observer | Read-only access to dashboards, inventory, incidents, alerts, analytics, and audit trail |
| `responder` | Incident Responder | `incidents:manage`, `recovery:execute` (subject to runbook `min_role`) |
| `engineer` | Infrastructure Engineer | Responder permissions + `simulation:run`, `alert_rules:manage`, `runbooks_manage` |
| `admin` | Administrator | All permissions, including `settings:manage` and `users:manage` |

---

## Endpoints by Module

### Health & Platform (`/api/v1/health`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/health/live` | Public | Process liveness probe |
| `GET` | `/api/v1/health/ready` | Public | Database connectivity readiness probe |
| `GET` | `/api/v1/health/platform` | Authenticated | Real API/worker/database process health & stats |

### Authentication & Users (`/api/v1`)

| Method | Path | Permission | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/login` | Public (rate-limited) | Authenticate and issue `ub_session` cookie + JWT |
| `POST` | `/api/v1/auth/logout` | Public | Clear `ub_session` cookie |
| `GET` | `/api/v1/auth/me` | Authenticated | Current user profile and permissions |
| `GET` | `/api/v1/users/directory` | Authenticated | Brief user directory for incident assignment |
| `GET` | `/api/v1/users` | `users:manage` | List all users |
| `POST` | `/api/v1/users` | `users:manage` | Create user |
| `PATCH` | `/api/v1/users/{user_id}` | `users:manage` | Update user role or status |

### Dashboard & Search (`/api/v1`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/dashboard/overview` | Authenticated | Fleet summary, active incidents, worker status, utilization |
| `GET` | `/api/v1/search` | Authenticated | Global search across servers, branches, and incidents |

### Inventory (`/api/v1`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/branches` | Authenticated | List banking branches with availability rollups |
| `GET` | `/api/v1/branches/{branch_id}` | Authenticated | Branch detail with hosted servers |
| `GET` | `/api/v1/servers` | Authenticated | Paginated server inventory with filters |
| `GET` | `/api/v1/servers/{server_id}` | Authenticated | Server detail and active fault state |
| `GET` | `/api/v1/servers/{server_id}/metrics` | Authenticated | Raw or hourly metric time-series |

### Alerts & Rules (`/api/v1`)

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/alerts` | Authenticated | Paginated firing/resolved alerts |
| `GET` | `/api/v1/alerts/summary` | Authenticated | Alert counts by severity and state |
| `POST` | `/api/v1/alerts/{alert_id}/acknowledge` | `incidents:manage` | Acknowledge an alert |
| `GET` | `/api/v1/alert-rules` | Authenticated | List threshold alert rules |
| `PATCH` | `/api/v1/alert-rules/{rule_id}` | `alert_rules:manage` | Enable/disable or tune rule thresholds |
| `GET` | `/api/v1/alert-rules/metrics` | Authenticated | Supported metric keys for rules |

### Incidents (`/api/v1/incidents`)

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/incidents` | Authenticated | Paginated incidents with status/severity/branch filters |
| `GET` | `/api/v1/incidents/{incident_ref}` | Authenticated | Incident detail by numeric ID or reference (`INC-00001`) |
| `GET` | `/api/v1/incidents/{incident_ref}/timeline` | Authenticated | Chronological incident events and notes |
| `POST` | `/api/v1/incidents/{incident_ref}/acknowledge` | `incidents:manage` | Transition `detected` -> `acknowledged` |
| `POST` | `/api/v1/incidents/{incident_ref}/transition` | `incidents:manage` | Transition incident state (`investigating`, etc.) |
| `POST` | `/api/v1/incidents/{incident_ref}/assign` | `incidents:manage` | Assign incident to an operator |
| `POST` | `/api/v1/incidents/{incident_ref}/notes` | `incidents:manage` | Append operator note to timeline |
| `POST` | `/api/v1/incidents/{incident_ref}/resolve` | `incidents:manage` | Manually resolve incident with summary |
| `POST` | `/api/v1/incidents/{incident_ref}/close` | `incidents:manage` | Close resolved incident |
| `POST` | `/api/v1/incidents/{incident_ref}/recovery` | `recovery:execute` | Queue recovery runbook execution (`202 Accepted`) |

### Recovery & Runbooks (`/api/v1`)

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/runbooks` | Authenticated | List runbooks with 30-day execution & success stats |
| `PATCH` | `/api/v1/runbooks/{runbook_id}` | `runbooks_manage` | Update runbook enabled state or retry settings |
| `GET` | `/api/v1/recovery/actions` | Authenticated | List allowlisted recovery actions |
| `GET` | `/api/v1/recovery/executions` | Authenticated | Paginated recovery execution history |
| `GET` | `/api/v1/recovery/executions/{execution_id}` | Authenticated | Execution detail with step results and verification |
| `POST` | `/api/v1/recovery/executions/{execution_id}/cancel` | `recovery:execute` | Cancel a pending execution |

### Failure Simulation (`/api/v1/simulation`)

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/simulation/scenarios` | Authenticated | List available fault scenarios |
| `GET` | `/api/v1/simulation/faults` | Authenticated | List fault injections |
| `GET` | `/api/v1/simulation/faults/{fault_id}` | Authenticated | Fault injection detail |
| `POST` | `/api/v1/simulation/faults` | `simulation:run` | Inject a simulated fault on a target server |
| `POST` | `/api/v1/simulation/faults/{fault_id}/clear` | `simulation:run` | Clear an active simulated fault |

### Analytics, Audit & Settings (`/api/v1`)

| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/analytics/reliability` | Authenticated | Availability, MTTD, MTTR, and recovery KPIs |
| `GET` | `/api/v1/audit` | Authenticated | Paginated append-only audit trail |
| `GET` | `/api/v1/settings` | Authenticated | Runtime settings and environment metadata |
| `PUT` | `/api/v1/settings/{key}` | `settings:manage` | Update runtime configuration key |

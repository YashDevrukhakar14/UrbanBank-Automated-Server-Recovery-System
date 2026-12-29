# UrbanBank Reliability Runbook

UrbanBank is a demonstration reliability platform. Simulated branch agents are
not production banking systems. Use these procedures only against a local or
explicitly authorized demonstration deployment.

## Initial triage

1. Check the Grafana Fleet dashboard and the `urbanbank-api` and
   `urbanbank-worker` Prometheus targets.
2. Check `docker compose ps` and `docker compose logs --since=15m api worker
   postgres prometheus`.
3. Use `GET /api/v1/health/ready` to distinguish API liveness from database
   readiness. Do not treat `/health/live` as a dependency check.
4. Record the incident ID, alert, first-seen time, and actions in the incident
   timeline. Do not put credentials or tokens in incident notes.

## API unavailable / readiness failing

1. Inspect API and database logs and the `up` state in Prometheus.
2. Check PostgreSQL health with `docker compose exec postgres pg_isready`.
3. If PostgreSQL is unhealthy, preserve logs and inspect disk and container
   resource pressure before restarting anything.
4. Restore the dependency first, then verify `/api/v1/health/ready` returns
   HTTP 200 and frontend smoke checks pass.
5. Escalate if data integrity, migration state, or backup integrity is unclear.

## Worker unavailable / monitoring cycles slow

1. Check worker logs for database connection, advisory-lock, and monitoring
   cycle errors.
2. Confirm one worker holds leadership; additional workers should remain
   standby and not duplicate monitoring actions.
3. Inspect resource pressure and compare p95 cycle duration with
   `MONITOR_INTERVAL_SECONDS`.
4. Verify metrics advance and the Failure Lab can detect a known injected
   fault before considering monitoring recovered.

## Recovery escalation or high failure ratio

1. Inspect the recovery execution, runbook, attempt count, and verification
   probe result.
2. Check that the selected scenario is recoverable and the simulation adapter
   is operating only on simulated state.
3. Do not repeatedly queue recovery while the original execution is still
   running or verification remains unhealthy.
4. After the dependency or fault is understood, run one controlled recovery
   and confirm a fresh health probe is clear before resolving the incident.
5. Preserve failed attempts and include the actual failure reason in the
   incident timeline.

## Backup and restore

1. Create a backup with `scripts/backup.sh` (or `scripts/backup.ps1` on
   Windows); the shell script checks the custom-format archive with `pg_restore
   --list` before reporting success. Retain the generated archive outside the
   running database volume.
2. Confirm the archive exists, is non-empty, and record its checksum and
   creation time.
3. Restore only into an isolated demonstration environment using
   `scripts/restore.sh` (or `scripts/restore.ps1`); the restore script prompts
   before replacing database state.
4. Run the application health and smoke checks, then verify expected schema
   and seed records. Do not call a backup verified until a restore has been
   tested successfully.

## Controlled failure and recovery measurement

1. Start the stack and run `python3 scripts/healthcheck.py --wait 180`.
2. Authenticate as the engineer role and inject one documented Failure Lab
   scenario against a simulated server.
3. Use `scripts/smoke_test.py --report reports/reliability-smoke.json` to record
   one controlled run. It records server-side MTTD (`detected_at - onset_at`),
   server-side MTTR (`resolved_at - detected_at`), wall-clock detection and
   recovery durations, attempt count, and verified outcome.
4. Repeat each scenario at least five times, report every run and percentile,
   and identify clock/time-scale configuration.
5. Never infer measured MTTD, MTTR, availability, or recovery success from the
   SLO thresholds or Grafana panels when no experiment data was collected.

## Prometheus rule validation

```bash
docker run --rm \
  -v "$PWD/monitoring/prometheus:/etc/prometheus:ro" \
  --entrypoint promtool \
  prom/prometheus:v2.54.1 \
  check rules /etc/prometheus/rules/urbanbank-alerts.yml
```

The API error-budget alert uses the API request metric labels exposed by the
existing instrumentation. Recording rules only describe observed samples;
the alerts do not establish that the demonstration has met its SLO.

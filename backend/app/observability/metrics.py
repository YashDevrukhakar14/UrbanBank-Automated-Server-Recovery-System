"""Domain Prometheus metrics.

State gauges (servers by status, firing alerts, open incidents) are recomputed
from the database by the worker on every cycle, so they never drift. Counters
and histograms are incremented where the event happens (worker process).
The API process exposes HTTP metrics via prometheus-fastapi-instrumentator.
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

servers_by_status = Gauge("urbanbank_servers", "Monitored servers by status", ["status"])
branches_by_status = Gauge("urbanbank_branches", "Branches by worst server status", ["status"])
alerts_firing = Gauge("urbanbank_alerts_firing", "Firing alerts by severity", ["severity"])
incidents_open = Gauge("urbanbank_incidents_open", "Open incidents by severity", ["severity"])
fleet_resource_avg = Gauge("urbanbank_fleet_resource_avg_percent", "Fleet average utilisation", ["resource"])
fleet_availability = Gauge("urbanbank_fleet_available_ratio", "Share of servers available in the latest cycle")

incidents_opened_total = Counter("urbanbank_incidents_opened_total", "Incidents opened", ["category", "severity"])
incidents_resolved_total = Counter("urbanbank_incidents_resolved_total", "Incidents resolved", ["category", "via"])
alerts_fired_total = Counter("urbanbank_alerts_fired_total", "Alerts that started firing", ["rule", "severity"])
recovery_executions_total = Counter("urbanbank_recovery_executions_total", "Finished recovery executions",
                                    ["runbook", "outcome"])
recovery_escalations_total = Counter("urbanbank_recovery_escalations_total", "Incidents escalated after retries")

detection_latency_seconds = Histogram(
    "urbanbank_detection_latency_seconds", "Fault onset to incident detection",
    buckets=(1, 2, 5, 10, 15, 20, 30, 45, 60, 120, 300),
)
recovery_duration_seconds = Histogram(
    "urbanbank_recovery_duration_seconds", "Recovery execution wall time including verification",
    ["outcome"], buckets=(0.5, 1, 2, 5, 10, 20, 30, 60, 120),
)
monitoring_cycle_seconds = Histogram(
    "urbanbank_monitoring_cycle_seconds", "Duration of one monitoring cycle",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)
monitoring_samples_total = Counter("urbanbank_monitoring_samples_total", "Metric samples ingested")
worker_leader = Gauge("urbanbank_worker_leader", "1 if this worker holds the leader lock")

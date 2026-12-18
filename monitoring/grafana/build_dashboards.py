"""Generate the provisioned Grafana dashboards.

Dashboards are code: edit this file and run ``python monitoring/grafana/build_dashboards.py``
to regenerate ``monitoring/grafana/dashboards/*.json``. Grafana loads them read-only.
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).parent / "dashboards"
DS = {"type": "prometheus", "uid": "prometheus"}


class Board:
    def __init__(self) -> None:
        self.panels: list[dict] = []
        self.y = 0
        self.x = 0
        self.row_h = 0

    def _place(self, w: int, h: int) -> dict:
        if self.x + w > 24:
            self.x, self.y = 0, self.y + self.row_h
            self.row_h = 0
        pos = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.x += w
        self.row_h = max(self.row_h, h)
        return pos

    def row(self, title: str) -> None:
        if self.x:
            self.x, self.y, self.row_h = 0, self.y + self.row_h, 0
        self.panels.append({"type": "row", "title": title, "collapsed": False, "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1}, "panels": []})
        self.y += 1

    def add(self, kind: str, title: str, targets: list[tuple[str, str]], w: int = 6, h: int = 5,
            unit: str = "short", description: str = "", thresholds: list[tuple[str, float | None]] | None = None,
            stack: bool = False, decimals: int | None = None, **options) -> None:
        panel = {
            "type": kind,
            "title": title,
            "description": description,
            "datasource": DS,
            "gridPos": self._place(w, h),
            "targets": [{"refId": chr(65 + i), "expr": expr, "legendFormat": legend, "datasource": DS}
                        for i, (expr, legend) in enumerate(targets)],
            "fieldConfig": {
                "defaults": {
                    "unit": unit,
                    "thresholds": {"mode": "absolute", "steps": [
                        {"color": c, "value": v} for c, v in (thresholds or [("green", None)])]},
                    "color": {"mode": "thresholds" if kind in ("stat", "gauge") else "palette-classic"},
                    "custom": {"fillOpacity": 12, "lineWidth": 1, "stacking": {"mode": "normal" if stack else "none"},
                               "showPoints": "never"} if kind == "timeseries" else {},
                },
                "overrides": [],
            },
            "options": {"reduceOptions": {"calcs": ["lastNotNull"]}, "legend": {"displayMode": "list", "placement": "bottom"},
                        **options},
        }
        if decimals is not None:
            panel["fieldConfig"]["defaults"]["decimals"] = decimals
        self.panels.append(panel)

    def dump(self, uid: str, title: str, description: str, tags: list[str]) -> dict:
        return {
            "uid": uid, "title": title, "description": description, "tags": tags, "editable": False,
            "schemaVersion": 39, "version": 1, "refresh": "10s", "time": {"from": "now-1h", "to": "now"},
            "timezone": "browser", "graphTooltip": 1, "panels": self.panels,
            "templating": {"list": []}, "annotations": {"list": []},
        }


def fleet() -> dict:
    b = Board()
    b.row("Fleet state (simulated branch agents)")
    b.add("stat", "Servers unavailable", [('sum(urbanbank_servers{status="unavailable"})', "")],
          thresholds=[("green", None), ("red", 1)])
    b.add("stat", "Servers degraded", [('sum(urbanbank_servers{status="degraded"})', "")],
          thresholds=[("green", None), ("orange", 1)])
    b.add("stat", "Open critical incidents", [('sum(urbanbank_incidents_open{severity="critical"})', "")],
          thresholds=[("green", None), ("red", 1)])
    b.add("stat", "Fleet available (latest cycle)", [("urbanbank_fleet_available_ratio", "")], unit="percentunit",
          decimals=1, thresholds=[("red", None), ("orange", 0.95), ("green", 0.99)])
    b.add("timeseries", "Servers by status", [("sum by (status) (urbanbank_servers)", "{{status}}")], w=12, h=8,
          stack=True)
    b.add("timeseries", "Firing alerts by severity", [("sum by (severity) (urbanbank_alerts_firing)", "{{severity}}")],
          w=12, h=8, stack=True)
    b.row("Detection & recovery")
    b.add("timeseries", "Time to detect (p50 / p95)", [
        ("histogram_quantile(0.5, sum by (le) (rate(urbanbank_detection_latency_seconds_bucket[30m])))", "p50"),
        ("histogram_quantile(0.95, sum by (le) (rate(urbanbank_detection_latency_seconds_bucket[30m])))", "p95"),
    ], w=8, h=8, unit="s", description="Fault onset to incident creation, 30-minute window.")
    b.add("timeseries", "Recovery outcomes (per 15 min)", [
        ("sum by (outcome) (increase(urbanbank_recovery_executions_total[15m]))", "{{outcome}}")],
        w=8, h=8, stack=True)
    b.add("timeseries", "Recovery duration p95", [
        ("histogram_quantile(0.95, sum by (le, outcome) (rate(urbanbank_recovery_duration_seconds_bucket[30m])))",
         "{{outcome}}")], w=8, h=8, unit="s")
    b.add("timeseries", "Incidents opened (per 15 min)", [
        ("sum by (category) (increase(urbanbank_incidents_opened_total[15m]))", "{{category}}")], w=12, h=8, stack=True)
    b.add("timeseries", "Fleet average utilisation", [
        ("urbanbank_fleet_resource_avg_percent", "{{resource}}")], w=12, h=8, unit="percent")
    b.row("Monitoring worker")
    b.add("stat", "Worker is leader", [("max(urbanbank_worker_leader)", "")],
          thresholds=[("red", None), ("green", 1)], description="1 when a worker holds the Postgres advisory lock.")
    b.add("timeseries", "Monitoring cycle duration p95", [
        ("histogram_quantile(0.95, sum by (le) (rate(urbanbank_monitoring_cycle_seconds_bucket[5m])))", "p95")],
        w=9, h=6, unit="s")
    b.add("timeseries", "Samples ingested / s", [("rate(urbanbank_monitoring_samples_total[5m])", "samples/s")],
          w=9, h=6)
    return b.dump("urbanbank-fleet", "UrbanBank — Fleet reliability",
                  "Detection, incidents and verified recovery across the simulated branch fleet.",
                  ["urbanbank", "reliability"])


def api() -> dict:
    b = Board()
    b.row("Traffic & errors")
    b.add("stat", "Requests / s", [('sum(rate(http_requests_total{job="urbanbank-api"}[5m]))', "")], decimals=2)
    b.add("stat", "5xx ratio", [("urbanbank:http_errors:ratio5m", "")], unit="percentunit", decimals=2,
          thresholds=[("green", None), ("orange", 0.01), ("red", 0.05)])
    b.add("stat", "p95 latency", [("urbanbank:http_latency:p95_5m", "")], unit="s", decimals=3,
          thresholds=[("green", None), ("orange", 0.25), ("red", 1)])
    b.add("stat", "API up", [('up{job="urbanbank-api"}', "")], thresholds=[("red", None), ("green", 1)])
    b.add("timeseries", "Requests / s by handler", [("topk(10, urbanbank:http_requests:rate5m)", "{{handler}}")],
          w=12, h=8)
    b.add("timeseries", "Responses by status class", [
        ('sum by (status) (rate(http_requests_total{job="urbanbank-api"}[5m]))', "{{status}}")], w=12, h=8, stack=True)
    b.row("Latency")
    b.add("timeseries", "Latency quantiles", [
        ('histogram_quantile(0.5, sum by (le) (rate(http_request_duration_seconds_bucket{job="urbanbank-api"}[5m])))', "p50"),
        ("urbanbank:http_latency:p95_5m", "p95"),
        ('histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{job="urbanbank-api"}[5m])))', "p99"),
    ], w=12, h=8, unit="s")
    b.add("timeseries", "p95 by handler", [
        ('histogram_quantile(0.95, sum by (le, handler) (rate(http_request_duration_seconds_bucket{job="urbanbank-api"}[5m])))',
         "{{handler}}")], w=12, h=8, unit="s")
    b.row("Process")
    b.add("timeseries", "Resident memory", [
        ('process_resident_memory_bytes{job=~"urbanbank-api|urbanbank-worker"}', "{{job}}")], w=12, h=7, unit="bytes")
    b.add("timeseries", "CPU seconds / s", [
        ('rate(process_cpu_seconds_total{job=~"urbanbank-api|urbanbank-worker"}[5m])', "{{job}}")], w=12, h=7)
    return b.dump("urbanbank-api", "UrbanBank — API performance", "HTTP traffic, errors and latency of the API.",
                  ["urbanbank", "api"])


def postgres() -> dict:
    b = Board()
    b.add("stat", "PostgreSQL up", [("pg_up", "")], thresholds=[("red", None), ("green", 1)])
    b.add("stat", "Active connections", [('sum(pg_stat_activity_count{state="active"})', "")])
    b.add("stat", "Database size", [('pg_database_size_bytes{datname="urbanbank"}', "")], unit="bytes")
    b.add("stat", "Cache hit ratio", [(
        'sum(pg_stat_database_blks_hit{datname="urbanbank"}) / clamp_min(sum(pg_stat_database_blks_hit{datname="urbanbank"}) + sum(pg_stat_database_blks_read{datname="urbanbank"}), 1)',
        "")], unit="percentunit", decimals=2, thresholds=[("red", None), ("orange", 0.9), ("green", 0.99)])
    b.add("timeseries", "Transactions / s", [
        ('rate(pg_stat_database_xact_commit{datname="urbanbank"}[5m])', "commit"),
        ('rate(pg_stat_database_xact_rollback{datname="urbanbank"}[5m])', "rollback")], w=12, h=8)
    b.add("timeseries", "Connections by state", [("sum by (state) (pg_stat_activity_count)", "{{state}}")], w=12, h=8,
          stack=True)
    b.add("timeseries", "Rows written / s", [
        ('rate(pg_stat_database_tup_inserted{datname="urbanbank"}[5m])', "inserted"),
        ('rate(pg_stat_database_tup_updated{datname="urbanbank"}[5m])', "updated"),
        ('rate(pg_stat_database_tup_deleted{datname="urbanbank"}[5m])', "deleted")], w=12, h=8)
    b.add("timeseries", "Deadlocks & conflicts", [
        ('increase(pg_stat_database_deadlocks{datname="urbanbank"}[15m])', "deadlocks"),
        ('increase(pg_stat_database_conflicts{datname="urbanbank"}[15m])', "conflicts")], w=12, h=8)
    return b.dump("urbanbank-postgres", "UrbanBank — PostgreSQL", "Database health from postgres-exporter.",
                  ["urbanbank", "database"])


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, board in (("urbanbank-fleet", fleet()), ("urbanbank-api", api()), ("urbanbank-postgres", postgres())):
        (OUT / f"{name}.json").write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {name}.json ({len(board['panels'])} panels)")

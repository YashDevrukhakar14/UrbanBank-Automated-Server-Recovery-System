#!/usr/bin/env python3
"""Functional smoke test of a deployed stack: inject a simulated fault, wait for
detection, run the recovery runbook and confirm verification passed.

    DEMO_USER_PASSWORD=... python scripts/smoke_test.py [--base http://localhost:8080]

Used by the Jenkins "Smoke Test" stage and after Ansible deployments.
Prints measured detection and recovery latency.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
import urllib.error
import urllib.request


class Client:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/") + "/api/v1"
        self.token = ""

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(  # noqa: S310
            self.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {self.token}"} if self.token else {})},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"{method} {path} -> HTTP {exc.code}: {exc.read().decode()[:300]}") from exc


def wait_for(fn, timeout: float, what: str):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = fn()
        if value:
            return value
        time.sleep(1)
    raise SystemExit(f"Timed out after {timeout:.0f}s waiting for {what}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("SMOKE_BASE_URL", "http://localhost:8080"))
    ap.add_argument("--timeout", type=float, default=120)
    ap.add_argument("--report", type=Path, help="write the measured experiment as JSON")
    args = ap.parse_args()
    password = os.environ.get("DEMO_USER_PASSWORD")
    if not password:
        raise SystemExit("DEMO_USER_PASSWORD must be set")

    c = Client(args.base)
    c.token = c.call("POST", "/auth/login", {"email": "engineer@urbanbank.demo", "password": password})["access_token"]
    print("[ok] authenticated as engineer")

    busy = {f["server_id"] for f in c.call("GET", "/simulation/faults?status=active&page_size=200")["items"]}
    busy |= {i["server_id"] for i in c.call("GET", "/incidents?open_only=true&page_size=200")["items"]}
    servers = c.call("GET", "/servers?status=healthy&role=atm-gateway&page_size=50")["items"]
    server = next((s for s in servers if s["id"] not in busy), None)
    if server is None:
        raise SystemExit("No idle healthy server to test against")

    fault = c.call("POST", "/simulation/faults", {"server_id": server["id"], "scenario": "service_unavailable",
                                                  "severity": "critical", "note": "automated smoke test"})
    t0 = time.monotonic()
    print(f"[ok] injected simulated fault #{fault['id']} on {server['hostname']}")

    incident_id = wait_for(lambda: c.call("GET", f"/simulation/faults/{fault['id']}")["incident_id"], args.timeout,
                           "incident detection")
    detected_after = time.monotonic() - t0
    incident = c.call("GET", f"/incidents/{incident_id}")
    print(f"[ok] detected {incident['reference']} ({incident['category']}, {incident['severity']}) "
          f"after {detected_after:.1f}s wall-clock; server-side TTD {incident['time_to_detect_seconds']:.1f}s")

    runbook = next(r for r in incident["runbooks"] if r["key"] == "restart-service")
    c.call("POST", f"/incidents/{incident_id}/recovery", {"runbook_id": runbook["id"]})
    t1 = time.monotonic()
    final = wait_for(lambda: (lambda d: d if d["status"] in ("resolved", "investigating") else None)(
        c.call("GET", f"/incidents/{incident_id}")), args.timeout, "recovery verification")
    recovered_after = time.monotonic() - t1
    execution = final["executions"][0]
    if final["status"] != "resolved" or not execution["verification"].get("passed"):
        raise SystemExit(f"[FAIL] recovery not verified: status={final['status']} error={execution['error']}")
    measurement = {
        "scenario": "service_unavailable",
        "server": server["hostname"],
        "simulated_agent": True,
        "recovery_verified": True,
        "time_to_detect_seconds": incident["time_to_detect_seconds"],
        "detection_wall_seconds": round(detected_after, 3),
        "time_to_resolve_seconds": final["time_to_resolve_seconds"],
        "recovery_wall_seconds": round(recovered_after, 3),
        "recovery_attempts": len(final["executions"]),
    }
    if measurement["time_to_detect_seconds"] < 0 or measurement["time_to_resolve_seconds"] is None:
        raise SystemExit(f"[FAIL] invalid incident timing measurements: {measurement}")
    if measurement["time_to_resolve_seconds"] < 0:
        raise SystemExit(f"[FAIL] negative MTTR measurement: {measurement}")
    print("[measurement] " + json.dumps(measurement, sort_keys=True))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(measurement, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[ok] recovery '{execution['runbook_name']}' verified in {recovered_after:.1f}s "
          f"({execution['verification']['rules_evaluated']} rules passing)")

    c.call("POST", f"/incidents/{incident_id}/close")
    print("[ok] incident closed\n\nSmoke test passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

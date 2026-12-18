#!/usr/bin/env python3
"""Verify a running UrbanBank deployment end to end (stdlib only).

    python scripts/healthcheck.py [--base http://localhost:8080] [--prometheus http://localhost:9090]
                                  [--grafana http://localhost:3001] [--wait 120]

Exit code 0 only if every component answers correctly.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def get(url: str, timeout: float = 5.0) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 - operator-supplied URL
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, str(exc)


def checks(base: str, prometheus: str | None, grafana: str | None) -> list[tuple[str, bool, str]]:
    results = []
    status, body = get(f"{base}/healthz")
    results.append(("frontend /healthz", status == 200, f"HTTP {status}"))
    status, body = get(f"{base}/api/v1/health/ready")
    detail = body[:160]
    ok = status == 200
    if ok:
        data = json.loads(body)
        worker = data["checks"]["worker"]["status"]
        detail = f"database ok, worker {worker}"
        results.append(("worker heartbeat", worker == "running", f"worker status {worker}"))
    results.append(("api readiness (via frontend proxy)", ok, detail))
    status, body = get(f"{base}/")
    results.append(("console index.html", status == 200 and "UrbanBank" in body, f"HTTP {status}"))
    if prometheus:
        status, body = get(f"{prometheus}/api/v1/targets?state=active")
        if status == 200:
            targets = json.loads(body)["data"]["activeTargets"]
            down = [t["labels"]["job"] for t in targets if t["health"] != "up"]
            results.append(("prometheus targets", not down and len(targets) >= 4,
                            f"{len(targets)} targets" + (f", down: {', '.join(down)}" if down else ", all up")))
        else:
            results.append(("prometheus targets", False, f"HTTP {status}"))
    if grafana:
        status, body = get(f"{grafana}/api/health")
        results.append(("grafana", status == 200, f"HTTP {status}"))
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8080")
    ap.add_argument("--prometheus", default="http://localhost:9090")
    ap.add_argument("--grafana", default="http://localhost:3001")
    ap.add_argument("--no-observability", action="store_true", help="skip Prometheus and Grafana")
    ap.add_argument("--wait", type=int, default=0, help="retry for up to N seconds until healthy")
    args = ap.parse_args()
    prom = None if args.no_observability else args.prometheus
    graf = None if args.no_observability else args.grafana

    deadline = time.monotonic() + args.wait
    while True:
        results = checks(args.base.rstrip("/"), prom, graf)
        if all(ok for _, ok, _ in results) or time.monotonic() >= deadline:
            break
        time.sleep(3)
    for name, ok, detail in results:
        print(f"[{'ok  ' if ok else 'FAIL'}] {name}: {detail}")
    healthy = all(ok for _, ok, _ in results)
    print("\nDeployment healthy." if healthy else "\nDeployment NOT healthy.")
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())

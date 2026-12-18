#!/usr/bin/env python3
"""Check that this machine can run the UrbanBank stack. Exit code 1 if a requirement is missing."""

from __future__ import annotations

import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OK, WARN, FAIL = "ok  ", "warn", "FAIL"


def run(cmd: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)  # noqa: S603
        return proc.returncode, (proc.stdout or proc.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def port_free(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) != 0


def main() -> int:
    failures = 0

    def report(level: str, message: str) -> None:
        nonlocal failures
        failures += level == FAIL
        print(f"[{level}] {message}")

    report(OK if sys.version_info >= (3, 9) else FAIL, f"Python {sys.version.split()[0]} (scripts need 3.9+)")
    if shutil.which("docker") is None:
        report(FAIL, "docker CLI not found — install Docker Desktop or Docker Engine")
    else:
        code, out = run(["docker", "version", "--format", "{{.Server.Version}}"])
        report(OK if code == 0 else FAIL, f"Docker engine {out}" if code == 0 else "Docker engine not reachable — start Docker")
        code, out = run(["docker", "compose", "version", "--short"])
        report(OK if code == 0 else FAIL, f"Docker Compose {out}" if code == 0 else "docker compose plugin missing")
    report(OK if (ROOT / ".env").exists() else FAIL,
           ".env present" if (ROOT / ".env").exists() else ".env missing — run: python scripts/init_env.py")
    for port, name in ((8080, "console"), (9090, "Prometheus"), (3001, "Grafana")):
        report(OK if port_free(port) else WARN,
               f"port {port} ({name}) {'free' if port_free(port) else 'in use — set the *_PORT override in .env or stop the other service'}")
    print("\nAll required checks passed." if not failures else f"\n{failures} required check(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

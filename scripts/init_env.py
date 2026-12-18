#!/usr/bin/env python3
"""Create .env from .env.example with freshly generated secrets.

Never overwrites an existing .env (pass --force to regenerate, which you should
only do before the first `docker compose up`: the database keeps its password).
Prints where the demo password is stored, not the password itself.
"""

from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GENERATED = {
    "SECRET_KEY": lambda: secrets.token_urlsafe(48),
    "POSTGRES_PASSWORD": lambda: secrets.token_urlsafe(24),
    "DEMO_USER_PASSWORD": lambda: "ub-" + secrets.token_urlsafe(12),
    "GRAFANA_ADMIN_PASSWORD": lambda: secrets.token_urlsafe(18),
    "JENKINS_ADMIN_PASSWORD": lambda: secrets.token_urlsafe(18),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="overwrite an existing .env")
    args = parser.parse_args()

    example = ROOT / ".env.example"
    target = ROOT / ".env"
    if target.exists() and not args.force:
        print(f".env already exists at {target} — leaving it unchanged.")
        return 0

    lines = []
    for line in example.read_text(encoding="utf-8").splitlines():
        key = line.split("=", 1)[0].strip()
        if key in GENERATED and not line.lstrip().startswith("#"):
            line = f"{key}={GENERATED[key]()}"
        lines.append(line)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    print(f"Created {target} with generated secrets.")
    print("Demo sign-in password: see DEMO_USER_PASSWORD in .env (accounts: admin|engineer|responder|observer@urbanbank.demo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

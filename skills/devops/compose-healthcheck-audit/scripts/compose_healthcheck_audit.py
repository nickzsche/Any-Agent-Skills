#!/usr/bin/env python3
"""Audit a docker-compose file for missing or weak healthchecks.

Usage:
  docker compose config --format json > compose.json
  python3 compose_healthcheck_audit.py compose.json
  python3 compose_healthcheck_audit.py --self-test

Reads the resolved compose file as JSON (stdlib has no YAML parser, and resolving also
applies anchors, extends, overrides and .env) and prints one line per service: OK, MISSING,
or a reason (no start_period for slow starters, interval over 60 s, wget in the test).
Exit 0 when every service is OK, 1 when any service is flagged, 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SLOW_START_HINTS = ("java", "postgres", "mysql", "mariadb", "mongo", "elastic", "rabbitmq", "keycloak")


UNITS = {"h": 3600, "m": 60, "s": 1, "ms": 0.001, "us": 0.000001}


def seconds(duration: str) -> float:
    """Compose duration: '90s', '1m30s', '2m0s', '500ms'."""
    return sum(float(n) * UNITS[u] for n, u in re.findall(r"([\d.]+)(ms|us|h|m|s)", duration))


def audit(compose: dict) -> list[tuple[str, str]]:
    out = []
    for name, svc in (compose.get("services") or {}).items():
        hc = svc.get("healthcheck")
        if not hc or hc.get("disable"):
            out.append((name, "MISSING: no healthcheck"))
            continue
        test = hc.get("test")
        if test in ("NONE", ["NONE"]):
            out.append((name, "MISSING: healthcheck disabled with NONE"))
            continue
        if not test:
            out.append((name, "MISSING: healthcheck without test"))
            continue
        problems = []
        image = str(svc.get("image", "")).lower()  # not the whole service: a DATABASE_URL is not a slow image
        interval = str(hc.get("interval", ""))
        if seconds(interval) > 60:
            problems.append(f"interval {interval} > 60s")
        if "start_period" not in hc and any(h in image for h in SLOW_START_HINTS):
            problems.append("no start_period for a slow-starting image")
        command = test if isinstance(test, str) else " ".join(test)
        if "wget" in command and not any(b in image for b in ("busybox", "alpine")):
            problems.append("test uses wget; confirm the image has it")
        out.append((name, "; ".join(problems) if problems else "OK"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("compose", nargs="?", type=Path)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.compose:
        ap.error("compose file path required")
    if not args.compose.exists():
        print(f"error: {args.compose}: No such file or directory", file=sys.stderr)
        return 2
    try:
        data = json.loads(args.compose.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        print(f"error: {args.compose}: not JSON, run: docker compose config --format json > compose.json",
              file=sys.stderr)
        return 2
    rows = audit(data)
    if not rows:
        print("no services found", file=sys.stderr)
        return 2
    rc = 0
    for name, status in rows:
        print(f"{name:<24}{status}")
        rc = rc or status != "OK"
    return 1 if rc else 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    compose = {
        "services": {
            "web": {"image": "nginx", "healthcheck": {"test": ["CMD", "curl", "-f", "http://localhost"], "interval": "30s"}},
            "db": {"image": "postgres:16", "healthcheck": {"test": ["CMD-SHELL", "pg_isready"], "interval": "30s"}},
            "cache": {"image": "redis"},
            "slow": {"image": "app", "healthcheck": {"test": ["CMD", "true"], "interval": "120s"}},
            "off": {"image": "x", "healthcheck": {"disable": True}},
        }
    }
    rows = dict(audit(compose))
    assert rows["web"] == "OK", rows
    assert "start_period" in rows["db"], rows
    assert rows["cache"] == "MISSING: no healthcheck", rows
    assert "interval" in rows["slow"], rows
    assert rows["off"].startswith("MISSING"), rows
    # docker compose config prints 2m as "2m0s"; 1m0s is exactly the limit and passes
    assert (seconds("2m0s"), seconds("1m30s"), seconds("1h"), seconds("500ms")) == (120, 90, 3600, 0.5)

    def one(**svc) -> str:
        return audit({"services": {"x": svc}})[0][1]

    ok = {"test": ["CMD", "true"], "interval": "1m0s"}
    assert one(image="app", healthcheck=ok) == "OK"
    assert one(image="app", healthcheck={**ok, "interval": "2m0s"}) == "interval 2m0s > 60s"
    # talking to postgres does not make the app a postgres image
    assert one(image="app", environment={"DATABASE_URL": "postgres://db"}, healthcheck=ok) == "OK"
    assert one(image="app", healthcheck={"test": ["NONE"]}).startswith("MISSING")
    assert "wget" in one(image="app", healthcheck={"test": ["CMD-SHELL", "wget -q localhost"]})
    assert one(image="nginx:alpine", healthcheck={"test": ["CMD-SHELL", "wget -q localhost"]}) == "OK"
    print("self-test OK")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

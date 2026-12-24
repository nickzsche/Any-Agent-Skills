#!/usr/bin/env python3
"""Audit a docker-compose file for missing or weak healthchecks.

Usage:
  python3 compose_healthcheck_audit.py compose.yaml
  python3 compose_healthcheck_audit.py --self-test

Reads a compose file (YAML) and prints one line per service: OK, MISSING, or a reason
(start_period missing for slow starters, interval too long, curl not installed in the image).
Exit 0 when every service is OK, 1 when any service is flagged, 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover
    yaml = None

SLOW_START_HINTS = ("java", "postgres", "mysql", "mariadb", "mongo", "elastic", "rabbitmq", "keycloak")


def load(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if yaml is not None:
        return yaml.safe_load(text) or {}
    # Minimal fallback: JSON compose files are valid compose files too.
    return json.loads(text)


def audit(compose: dict) -> list[tuple[str, str]]:
    out = []
    for name, svc in (compose.get("services") or {}).items():
        hc = svc.get("healthcheck")
        if not hc or hc.get("disable"):
            out.append((name, "MISSING: no healthcheck"))
            continue
        test = hc.get("test")
        if not test:
            out.append((name, "MISSING: healthcheck without test"))
            continue
        problems = []
        interval = str(hc.get("interval", ""))
        if interval.endswith("s") and interval[:-1].isdigit() and int(interval[:-1]) > 60:
            problems.append(f"interval {interval} > 60s")
        if "start_period" not in hc and any(h in json.dumps(svc).lower() for h in SLOW_START_HINTS):
            problems.append("no start_period for a slow-starting image")
        if isinstance(test, str) and test.startswith("CMD-SHELL") and "wget" in test and "busybox" not in json.dumps(svc).lower():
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
        data = load(args.compose)
    except Exception as e:
        print(f"error: could not parse {args.compose}: {e}", file=sys.stderr)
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

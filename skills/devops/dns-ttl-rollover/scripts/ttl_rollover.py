#!/usr/bin/env python3
"""Plan a DNS TTL rollover: lower TTL, wait, cut over, restore.

Usage: python3 ttl_rollover.py --current-ttl 86400 --target-ttl 300 --cutover-in 48h [--now 2026-12-24T12:00:00]
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta

DUR_RE = re.compile(r"^(\d+)\s*(s|m|h|d)$", re.I)
UNIT = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def parse_duration(s: str) -> int:
    m = DUR_RE.match(s.strip())
    if not m:
        raise ValueError(f"duration must look like 90s, 45m, 12h or 3d, got {s!r}")
    return int(m.group(1)) * UNIT[m.group(2).lower()]


def plan(current_ttl: int, target_ttl: int, cutover_in_s: int, now: datetime) -> dict:
    for name, v in (("current TTL", current_ttl), ("target TTL", target_ttl), ("cutover", cutover_in_s)):
        if v <= 0:
            raise ValueError(f"{name} must be positive")
    if target_ttl >= current_ttl:
        raise ValueError("target TTL must be lower than current TTL for a rollover")
    wait = current_ttl  # time for the last old-TTL answer to expire everywhere
    step1 = now
    step2 = step1 + timedelta(seconds=wait)
    cutover = now + timedelta(seconds=cutover_in_s)
    if cutover < step2:
        cutover = step2
    restore = cutover + timedelta(seconds=target_ttl)
    return {
        "lower_ttl_at": step1.isoformat(timespec="minutes"),
        "old_ttl_expired_at": step2.isoformat(timespec="minutes"),
        "cutover_at": cutover.isoformat(timespec="minutes"),
        "restore_ttl_at": restore.isoformat(timespec="minutes"),
        "wait_after_lower_s": wait,
        "feasible": cutover_in_s >= wait,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--current-ttl", type=int, required=True, help="TTL currently published (seconds)")
    ap.add_argument("--target-ttl", type=int, required=True, help="TTL to publish during the switch (seconds)")
    ap.add_argument("--cutover-in", required=True, help="desired time until cutover, e.g. 48h, 2d, 90m")
    ap.add_argument("--now", help="ISO start time; default = now")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now) if a.now else datetime.now()
    try:
        r = plan(a.current_ttl, a.target_ttl, parse_duration(a.cutover_in), now)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"DNS TTL rollover (old {a.current_ttl}s → {a.target_ttl}s)")
    print(f"1. lower TTL to {a.target_ttl}s     {r['lower_ttl_at']}")
    print(f"2. old answers expired         {r['old_ttl_expired_at']}  (wait {r['wait_after_lower_s'] // 60} min)")
    print(f"3. change record               {r['cutover_at']}")
    print(f"4. restore TTL to {a.current_ttl}s     {r['restore_ttl_at']}")
    if not r["feasible"]:
        print(f"note: requested cutover was earlier than step 2; pushed forward by {r['wait_after_lower_s'] // 60} min")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    t0 = datetime(2026, 12, 24, 12, 0)
    r = plan(86400, 300, 48 * 3600, t0)
    assert r["old_ttl_expired_at"] == "2026-12-25T12:00", r
    assert r["cutover_at"] == "2026-12-26T12:00", r
    assert r["restore_ttl_at"] == "2026-12-26T12:05", r
    assert r["feasible"]
    early = plan(3600, 60, 600, t0)
    assert not early["feasible"] and early["cutover_at"] == "2026-12-24T13:00", early
    assert parse_duration("90s") == 90 and parse_duration("45m") == 2700 and parse_duration("12h") == 43200 and parse_duration("3d") == 259200
    for bad in ((300, 86400, 100, t0), (0, 300, 100, t0)):
        try:
            plan(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        parse_duration("soon")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for bad duration")
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

#!/usr/bin/env python3
"""Simulate GFS (grandfather-father-son) backup retention and count restore points.

Usage:
  python3 retention_math.py --start 2026-01-01 --days 365 --daily 7 --weekly 4 --monthly 12
  python3 retention_math.py --self-test
Policy: last N daily days, last N Sunday backups, last N first-of-month backups (union).
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta

DESC = "Simulate GFS backup retention and count restore points."


def simulate(start: date, days: int, daily: int, weekly: int, monthly: int) -> list[date]:
    if days <= 0 or min(daily, weekly, monthly) < 0:
        raise ValueError("days must be > 0 and retention counts >= 0")
    dates = [start + timedelta(days=i) for i in range(days)]
    keep: set[date] = set(dates[-daily:]) if daily else set()
    sundays = [d for d in dates if d.weekday() == 6]
    if weekly:
        keep |= set(sundays[-weekly:])
    firsts = [d for d in dates if d.day == 1]
    if monthly:
        keep |= set(firsts[-monthly:])
    return sorted(keep)


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    kept = simulate(date(2026, 1, 1), 30, 7, 4, 3)
    # last 7 days Jan 24-30, Sundays Jan 4/11/18/25, first of month Jan 1 -> 11 unique
    assert len(kept) == 11, kept
    assert kept[0] == date(2026, 1, 1) and kept[-1] == date(2026, 1, 30)
    assert date(2026, 1, 4) in kept and date(2026, 1, 11) in kept  # older weekly copies
    year = simulate(date(2026, 1, 1), 365, 7, 4, 12)
    assert len(year) == 22, (len(year), year[:3], year[-3:])
    assert year[0] == date(2026, 1, 1) and year[-1] == date(2026, 12, 31)
    assert simulate(date(2026, 1, 1), 1, 0, 0, 0) == []
    zero = simulate(date(2026, 1, 1), 10, 10, 0, 0)
    assert len(zero) == 10
    for bad in ((date(2026, 1, 1), 0, 7, 4, 12), (date(2026, 1, 1), 10, -1, 0, 0)):
        try:
            simulate(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted bad input {bad}")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=DESC)
    ap.add_argument("--start", help="first backup date, YYYY-MM-DD")
    ap.add_argument("--days", type=int, default=365)
    ap.add_argument("--daily", type=int, default=7)
    ap.add_argument("--weekly", type=int, default=4)
    ap.add_argument("--monthly", type=int, default=12)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.start:
        ap.error("--start is required")
    try:
        kept = simulate(date.fromisoformat(a.start), a.days, a.daily, a.weekly, a.monthly)
    except ValueError as e:
        print(f"error: {e}")
        return 1
    end = date.fromisoformat(a.start) + timedelta(days=a.days - 1)
    print(f"window           {a.start} .. {end} ({a.days} days)")
    print(f"policy           daily={a.daily} weekly={a.weekly} monthly={a.monthly}")
    print(f"restore points   {len(kept)}")
    print(f"oldest kept      {kept[0] if kept else '-'}")
    print(f"newest kept      {kept[-1] if kept else '-'}")
    print(f"raw days kept    {a.daily + a.weekly + a.monthly} (before dedupe)")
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

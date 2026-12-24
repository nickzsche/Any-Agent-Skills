#!/usr/bin/env python3
"""Build a watering calendar from per-plant intervals and a start date.

Usage:
  python3 watering_schedule.py --start 2026-06-01 --days 30 --plants "Fern:3,Succulent:14,Basil:2"
  python3 watering_schedule.py --self-test

Each plant is watered every N days starting on --start. Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta


def parse(s: str) -> list[tuple[str, int]]:
    out = []
    for item in s.split(","):
        name, _, n = item.partition(":")
        try:
            d = int(n)
        except ValueError as e:
            raise ValueError(f"bad interval in {item!r}") from e
        if not name.strip() or d < 1:
            raise ValueError(f"bad plant {item!r}: need Name:days with days >= 1")
        out.append((name.strip(), d))
    if not out:
        raise ValueError("no plants given")
    return out


def schedule(start: date, days: int, plants: list[tuple[str, int]]) -> list[tuple[date, list[str]]]:
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        todays = [n for n, every in plants if i % every == 0]
        if todays:
            out.append((d, todays))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", help="YYYY-MM-DD, first watering day")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--plants", help="Name:interval_days,...")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not (args.start and args.plants):
        ap.error("--start and --plants are required")
    try:
        start = date.fromisoformat(args.start)
        plants = parse(args.plants)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.days < 1:
        print("error: --days must be >= 1", file=sys.stderr)
        return 2
    rows = schedule(start, args.days, plants)
    print(f"Watering days: {len(rows)} of {args.days}")
    for d, names in rows:
        print(f"{d.isoformat()}  {', '.join(names)}")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    start = date(2026, 6, 1)
    rows = schedule(start, 7, [("Basil", 2), ("Succulent", 14)])
    assert [d.isoformat() for d, _ in rows] == ["2026-06-01", "2026-06-03", "2026-06-05", "2026-06-07"], rows
    assert rows[0][1] == ["Basil", "Succulent"]
    assert rows[1][1] == ["Basil"]
    for bad in ("", "Fern", "Fern:0", "Fern:x", ":3"):
        try:
            parse(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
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

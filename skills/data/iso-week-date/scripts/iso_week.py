#!/usr/bin/env python3
"""Convert between ISO 8601 week dates (2026-W01) and calendar dates.

Usage:
  python3 iso_week.py --date 2026-01-01            # -> ISO week, weekday
  python3 iso_week.py --week 2026-W01              # -> Monday..Sunday of that week
  python3 iso_week.py --weeks-in-year 2026         # -> 52 or 53
  python3 iso_week.py --self-test

Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta

WEEK_RE = re.compile(r"^(\d{4})-W(\d{2})$")


def week_bounds(year: int, week: int) -> tuple[date, date]:
    if week < 1 or week > date(year, 12, 28).isocalendar()[1]:
        raise ValueError(f"{year} has no week {week}")
    monday = date.fromisocalendar(year, week, 1)
    return monday, monday + timedelta(days=6)


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="calendar date YYYY-MM-DD")
    ap.add_argument("--week", help="ISO week YYYY-Www, e.g. 2026-W01")
    ap.add_argument("--weeks-in-year", type=int, metavar="YEAR")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        y, w, d = date(2026, 1, 1).isocalendar()
        assert (y, w, d) == (2026, 1, 4)
        lo, hi = week_bounds(2026, 1)
        assert (lo, hi) == (date(2025, 12, 29), date(2026, 1, 4))
        y, w, _ = date(2027, 1, 1).isocalendar()
        assert (y, w) == (2026, 53)
        assert date(2026, 12, 28).isocalendar()[1] == 53
        try:
            week_bounds(2025, 53)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("iso_week: self-test passed")
        return 0

    if not (a.date or a.week or a.weeks_in_year):
        ap.error("one of --date, --week, --weeks-in-year is required")

    try:
        if a.date:
            y, m, d = (int(x) for x in a.date.split("-"))
            dt = date(y, m, d)
            iy, iw, wd = dt.isocalendar()
            print(f"iso_week     {iy}-W{iw:02d}")
            print(f"iso_day      {wd}  ({dt.strftime('%A')})")
            print(f"week_monday  {week_bounds(iy, iw)[0]}")
        elif a.week:
            m = WEEK_RE.match(a.week)
            if not m:
                raise ValueError("week must look like 2026-W01")
            lo, hi = week_bounds(int(m[1]), int(m[2]))
            for i in range(7):
                print(f"{lo + timedelta(days=i)}  day {i + 1}")
        else:
            n = date(a.weeks_in_year, 12, 28).isocalendar()[1]
            print(f"weeks_in_year  {n}")
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(run())
    except OSError as e:
        raise SystemExit(_file_error(e))

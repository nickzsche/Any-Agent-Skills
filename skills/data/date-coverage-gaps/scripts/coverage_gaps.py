#!/usr/bin/env python3
"""Check whether a date range has gaps or overlaps compared with a reference period.

Usage:
  python3 coverage_gaps.py --start 2026-01-01 --end 2026-12-31 --ranges 2026-01-01:2026-03-31,2026-04-10:2026-12-31
  python3 coverage_gaps.py --self-test

Inclusive dates. Exit 0 when fully covered, 1 when gaps or overlaps exist, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta


def parse(s: str) -> date:
    y, m, d = map(int, s.split("-"))
    return date(y, m, d)


def normalize(ranges: list[tuple[date, date]]) -> list[tuple[date, date]]:
    return sorted((min(a, b), max(a, b)) for a, b in ranges)


def gaps(start: date, end: date, ranges: list[tuple[date, date]]) -> list[tuple[date, date]]:
    out, cur = [], start
    for a, b in normalize(ranges):
        if b < cur:
            continue
        if a > cur:
            out.append((cur, a - timedelta(days=1)))
        cur = max(cur, b + timedelta(days=1))
        if cur > end:
            break
    if cur <= end:
        out.append((cur, end))
    return out


def overlaps(ranges: list[tuple[date, date]]) -> list[tuple[tuple[date, date], tuple[date, date]]]:
    rs, out = normalize(ranges), []
    for i in range(len(rs) - 1):
        if rs[i + 1][0] <= rs[i][1]:
            out.append((rs[i], rs[i + 1]))
    return out


def fmt(d: date) -> str:
    return d.isoformat()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--ranges", help="comma-separated YYYY-MM-DD:YYYY-MM-DD")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        s, e = date(2026, 1, 1), date(2026, 12, 31)
        g = gaps(s, e, [(date(2026, 1, 1), date(2026, 3, 31)), (date(2026, 4, 10), date(2026, 12, 31))])
        assert g == [(date(2026, 4, 1), date(2026, 4, 9))], g
        assert gaps(s, e, [(s, e)]) == []
        assert gaps(s, e, [(date(2026, 1, 5), date(2026, 1, 9))]) == [
            (s, date(2026, 1, 4)), (date(2026, 1, 10), e)]
        ov = overlaps([(s, date(2026, 3, 31)), (date(2026, 3, 30), e)])
        assert ov == [((s, date(2026, 3, 31)), (date(2026, 3, 30), e))], ov
        assert overlaps([(s, date(2026, 1, 5)), (date(2026, 1, 6), e)]) == []
        print("coverage_gaps: self-test passed")
        return 0
    if not (a.start and a.end and a.ranges):
        ap.error("--start, --end and --ranges are required")
    try:
        s, e = parse(a.start), parse(a.end)
        rs: list[tuple[date, date]] = [tuple(parse(x) for x in r.split(":")) for r in a.ranges.split(",")]  # type: ignore[misc]
    except ValueError as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 2
    if s > e:
        print("error: start is after end", file=sys.stderr)
        return 2
    g, ov = gaps(s, e, rs), overlaps(rs)
    print(f"Period {fmt(s)}..{fmt(e)} ({(e - s).days + 1} days)")
    if g:
        print(f"Gaps ({len(g)}):")
        for x, y in g:
            print(f"  {fmt(x)}..{fmt(y)} ({(y - x).days + 1} days)")
    else:
        print("Gaps: none — fully covered")
    if ov:
        print(f"Overlaps ({len(ov)}):")
        for (x1, y1), (x2, y2) in ov:
            print(f"  {fmt(x1)}..{fmt(y1)} overlaps {fmt(x2)}..{fmt(y2)}")
    else:
        print("Overlaps: none")
    return 1 if g or ov else 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

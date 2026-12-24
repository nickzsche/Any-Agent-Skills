#!/usr/bin/env python3
"""Find missing and duplicate dates in a CSV date column.

Usage:
  python3 date_gaps.py --csv events.csv --column date [--freq day|week|month] [--json]
  python3 date_gaps.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path


def parse_date(s: str) -> dt.date | None:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def step(d: dt.date, freq: str) -> dt.date:
    if freq == "day":
        return d + dt.timedelta(days=1)
    if freq == "week":
        return d + dt.timedelta(days=7)
    raise ValueError(f"month steps are anchored on the first date; use expected_dates()")


def expected_dates(first: dt.date, last: dt.date, freq: str) -> list[dt.date]:
    """Expected dates from first to last inclusive; month steps keep first.day as the anchor."""
    if freq != "month":
        out, cur = [], first
        while cur <= last:
            out.append(cur)
            cur = step(cur, freq)
        return out
    import calendar
    out = []
    n = (last.year * 12 + last.month) - (first.year * 12 + first.month)
    for k in range(n + 1):
        y, m = divmod(first.year * 12 + (first.month - 1) + k, 12)
        m += 1
        out.append(dt.date(y, m, min(first.day, calendar.monthrange(y, m)[1])))
    return out


def analyse(rows: list[str], column: str, freq: str) -> dict:
    counts: dict[dt.date, int] = {}
    bad: list[str] = []
    for raw in rows:
        d = parse_date(raw)
        if d is None:
            bad.append(raw.strip())
        else:
            counts[d] = counts.get(d, 0) + 1
    if not counts:
        return {"dates": 0, "gaps": [], "duplicates": [], "unparsed": bad, "first": None, "last": None}
    first, last = min(counts), max(counts)
    gaps = [d.isoformat() for d in expected_dates(first, last, freq) if d not in counts]
    dups = sorted(d.isoformat() for d, n in counts.items() if n > 1)
    return {
        "column": column,
        "frequency": freq,
        "dates": len(counts),
        "first": first.isoformat(),
        "last": last.isoformat(),
        "gaps": gaps,
        "duplicates": dups,
        "unparsed": bad,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--column", default="date")
    ap.add_argument("--freq", choices=["day", "week", "month"], default="day")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        res = analyse(["2026-01-01", "2026-01-02", "2026-01-02", "2026-01-04", "nope"], "d", "day")
        assert res["dates"] == 3, res
        assert res["gaps"] == ["2026-01-03"], res
        assert res["duplicates"] == ["2026-01-02"], res
        assert res["unparsed"] == ["nope"], res
        assert analyse(["2026-01-31"], "d", "month")["gaps"] == []
        # month steps anchor on the first date's day: 31 -> 28 (clamped) -> 31 -> 30, no drift
        assert analyse(["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"], "d", "month")["gaps"] == [], \
            "month drift: 01-31, 02-28, 03-31, 04-30 must yield 0 gaps"
        assert analyse(["2026-01-31", "2026-03-31"], "d", "month")["gaps"] == ["2026-02-28"], "feb clamp"
        assert analyse(["2026-01-15", "2026-03-15"], "d", "month")["gaps"] == ["2026-02-15"]
        assert analyse(["2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31"], "d", "month")["gaps"] == [], "year rollover"
        assert analyse(["2026-01-01", "2026-01-15"], "d", "week")["gaps"] == ["2026-01-08"], "week gaps"
        print("self-test ok")
        return 0

    if not a.csv:
        ap.error("--csv is required")
    with open(a.csv, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if a.column not in (reader.fieldnames or []):
            print(f"column '{a.column}' not found; columns: {reader.fieldnames}", file=sys.stderr)
            return 2
        rows = [r[a.column] for r in reader]
    res = analyse(rows, a.column, a.freq)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Date gaps ({ {'day': 'daily', 'week': 'weekly', 'month': 'monthly'}[a.freq] }, column '{a.column}')")
        print(f"range           {res['first']} .. {res['last']} ({res['dates']} dates)")
        print(f"missing         {len(res['gaps'])}")
        for g in res["gaps"][:20]:
            print(f"  - {g}")
        if len(res["gaps"]) > 20:
            print(f"  ... {len(res['gaps']) - 20} more")
        print(f"duplicate dates {len(res['duplicates'])}")
        for d in res["duplicates"][:20]:
            print(f"  - {d}")
        print(f"unparseable     {len(res['unparsed'])}")
    return 1 if res["gaps"] or res["unparsed"] else 0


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

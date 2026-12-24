#!/usr/bin/env python3
"""Build histogram buckets from a list of numbers, with a chosen bucket count or width.

Usage:
  python3 histogram_buckets.py --values 1,2,2,3,7,8,9,20 --bins 4
  python3 histogram_buckets.py --values 1,2,2,3,7,8,9,20 --width 5
  python3 histogram_buckets.py --self-test

Prints bucket ranges, counts and an ASCII bar. Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence


def buckets(values: Sequence[float], bins: int | None = None, width: float | None = None) -> list[tuple[float, float, int]]:
    if not values:
        raise ValueError("no values given")
    lo, hi = min(values), max(values)
    if bins is not None:
        if bins < 1:
            raise ValueError("bins must be >= 1")
        w = (hi - lo) / bins or 1.0
    else:
        if width is None or width <= 0:
            raise ValueError("width must be > 0")
        w = width
        bins = int((hi - lo) // w) + 1
    out = []
    for i in range(bins):
        a, b = lo + i * w, lo + (i + 1) * w
        last = i == bins - 1
        count = sum(1 for v in values if (a <= v < b) or (last and a <= v <= b + 1e-12))
        out.append((a, b, count))
    return out


def render(rows: list[tuple[float, float, int]], bar_width: int = 30) -> str:
    peak = max((r[2] for r in rows), default=0) or 1
    lines = []
    for a, b, c in rows:
        bar = "#" * round(c / peak * bar_width)
        lines.append(f"{a:>9.2f} - {b:<9.2f} {c:>4}  {bar}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--values", help="comma-separated numbers")
    ap.add_argument("--bins", type=int)
    ap.add_argument("--width", type=float)
    ap.add_argument("--bar-width", type=int, default=30)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.values:
        ap.error("--values is required")
    try:
        vals = [float(x) for x in args.values.split(",")]
        rows = buckets(vals, args.bins, args.width)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.bar_width < 1:
        print("error: --bar-width must be >= 1", file=sys.stderr)
        return 2
    print(f"{len(vals)} values, min {min(vals):g}, max {max(vals):g}, {len(rows)} buckets")
    print(render(rows, args.bar_width))
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    vals = [1, 2, 2, 3, 7, 8, 9, 20]
    rows = buckets(vals, bins=4)
    assert sum(r[2] for r in rows) == 8, rows
    assert [round(r[2]) for r in rows] == [4, 3, 0, 1], rows
    # width mode: 1-6, 6-11, 11-16, 16-21
    rows = buckets(vals, width=5)
    assert len(rows) == 4 and sum(r[2] for r in rows) == 8, rows
    assert rows[0][2] == 4 and rows[1][2] == 3 and rows[2][2] == 0 and rows[3][2] == 1, rows
    assert buckets([5], bins=3)[0][2] == 1  # single value lands in the first bucket
    for fn in (lambda: buckets([]), lambda: buckets([1, 2], bins=0), lambda: buckets([1, 2], width=0)):
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    out = render([(0, 1, 2), (1, 2, 1)], bar_width=10)
    assert "##########" in out and "#####" in out, out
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

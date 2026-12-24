#!/usr/bin/env python3
"""Flag outliers per numeric CSV column with the IQR rule.

Usage:
  python3 outlier_iqr.py data.csv [--k 1.5] [--json]
  python3 outlier_iqr.py --self-test

A row is an outlier for a column when its value is outside
[Q1 - k*IQR, Q3 + k*IQR] (quartiles by linear interpolation).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys


def quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        raise ValueError("empty column")
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def bounds(vals: list[float], k: float) -> tuple[float, float]:
    s = sorted(vals)
    q1, q3 = quantile(s, 0.25), quantile(s, 0.75)
    iqr = q3 - q1
    return q1 - k * iqr, q3 + k * iqr


def analyse(rows: list[dict], k: float) -> list[dict]:
    numeric = []
    for key in rows[0]:
        try:
            [float(r[key]) for r in rows]
        except ValueError:
            continue
        numeric.append(key)
    out = []
    for key in numeric:
        vals = [float(r[key]) for r in rows]
        lo, hi = bounds(vals, k)
        flagged = [i for i, v in enumerate(vals) if v < lo or v > hi]
        out.append({"column": key, "low": round(lo, 4), "high": round(hi, 4),
                    "count": len(flagged),
                    "rows": [{"line": i + 2, "value": vals[i]} for i in flagged]})
    return out


def read_rows(text: str) -> list[dict]:
    rows = list(csv.DictReader(text.splitlines()))
    rows = [r for r in rows if any(v.strip() for v in r.values())]
    if not rows:
        raise ValueError("empty input")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", help="CSV with header (default stdin)")
    ap.add_argument("--k", type=float, default=1.5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        res = analyse([{"v": x} for x in [1, 2, 3, 4, 5, 6, 7, 100]], 1.5)
        assert res[0]["count"] == 1 and res[0]["rows"][0]["value"] == 100, res
        res = analyse([{"v": x} for x in [1, 2, 3, 4, 5, 6, 7, 8]], 1.5)
        assert res[0]["count"] == 0, res
        text = "id,v\na,1\nb,2\n"
        res = analyse(read_rows(text), 1.5)
        assert res[0]["column"] == "v" and res[0]["count"] == 0, res
        print("self-test ok")
        return 0

    try:
        text = open(args.file).read() if args.file else sys.stdin.read()
        res = analyse(read_rows(text), args.k)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    if not res:
        print("no numeric columns")
        return 0
    for c in res:
        print(f"{c['column']}: bounds [{c['low']}, {c['high']}] -> {c['count']} outlier(s)")
        for r in c["rows"]:
            print(f"  line {r['line']}: {r['value']}")
    return 0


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

#!/usr/bin/env python3
"""Pivot a CSV: one row per group, one column per sub-group, aggregate a value.

Usage:
  python3 pivot_table.py data.csv --rows region --cols quarter --value sales --op sum
  python3 pivot_table.py --self-test

Ops: sum, mean, min, max, count. Missing cells print as "-".
"""
from __future__ import annotations

import argparse
import csv
import json
import sys

OPS = {
    "sum": sum,
    "mean": lambda v: sum(v) / len(v),
    "min": min,
    "max": max,
    "count": len,
}


def pivot(rows: list[dict], rkey: str, ckey: str, vkey: str, op: str) -> dict:
    cells: dict[str, dict[str, list[float]]] = {}
    cols: list[str] = []
    for r in rows:
        rk, ck = r[rkey], r[ckey]
        if ck not in cols:
            cols.append(ck)
        cells.setdefault(rk, {}).setdefault(ck, []).append(float(r[vkey]))
    cols.sort()
    table = {}
    for rk in cells:
        table[rk] = {ck: round(OPS[op](cells[rk][ck]), 4) for ck in cols if ck in cells[rk]}
    return {"columns": cols, "rows": table}


def read_rows(text: str) -> list[dict]:
    rows = list(csv.DictReader(text.splitlines()))
    rows = [r for r in rows if any(v.strip() for v in r.values())]
    if not rows:
        raise ValueError("empty input")
    return rows


def render(p: dict, op: str, vkey: str) -> str:
    all_vals = [v for r in p["rows"].values() for v in r.values()]
    width = max([len(str(v)) for v in all_vals] + [len(vkey), 4])
    head = f"{op}({vkey})".rjust(width)
    lines = [f"{'':<20}" + "".join(c[:width].rjust(width + 2) for c in p["columns"])]
    for rk in p["rows"]:
        cells = ""
        for ck in p["columns"]:
            v = p["rows"][rk].get(ck)
            cells += (("-" if v is None else f"{v:g}")).rjust(width + 2)
        lines.append(f"{rk:<20}{cells}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--rows")
    ap.add_argument("--cols")
    ap.add_argument("--value")
    ap.add_argument("--op", default="sum", choices=sorted(OPS))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        pass
        text = ("region,quarter,sales\nEast,Q1,10\nEast,Q2,20\nWest,Q1,5\n"
                "East,Q1,30\nWest,Q3,7\n")
        p = pivot(read_rows(text), "region", "quarter", "sales", "sum")
        assert p["columns"] == ["Q1", "Q2", "Q3"], p
        assert p["rows"]["East"] == {"Q1": 40, "Q2": 20}, p
        assert p["rows"]["West"]["Q3"] == 7, p
        p = pivot(read_rows(text), "region", "quarter", "sales", "mean")
        assert p["rows"]["East"]["Q1"] == 20, p
        print("self-test ok")
        return 0

    if not (args.rows and args.cols and args.value):
        ap.error('--rows, --cols and --value are required')
    try:
        text = open(args.file).read() if args.file else sys.stdin.read()
        p = pivot(read_rows(text), args.rows, args.cols, args.value, args.op)
    except (ValueError, KeyError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(p, indent=2) if args.json else render(p, args.op, args.value))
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

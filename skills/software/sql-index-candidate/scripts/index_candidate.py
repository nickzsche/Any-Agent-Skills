#!/usr/bin/env python3
"""Estimate whether an index on WHERE columns is worth it for a query."""
import argparse
import json

# an index is pointless once it has to touch more than this fraction of the table
MAX_USEFUL_FRACTION = 0.10
# building/maintaining it is not worth it below this scan reduction
MIN_SPEEDUP = 10.0
# below this table size a seq scan is a few pages anyway; not worth an index
MIN_ROWS = 10_000


def estimate(rows, selectivities):
    if rows <= 0:
        raise ValueError("rows must be > 0")
    if not selectivities:
        raise ValueError("give at least one column:selectivity")
    for c, s in selectivities.items():
        if not (0 < s <= 1):
            raise ValueError(f"selectivity for {c} must be in (0, 1]")
    touched = rows
    for s in selectivities.values():
        touched *= s
    touched = max(touched, 1.0)
    speedup = rows / touched
    fraction = touched / rows
    # equality predicates: most selective column first (narrowest start)
    order = sorted(selectivities, key=lambda c: selectivities[c])
    if fraction > MAX_USEFUL_FRACTION:
        verdict = "skip: index touches too many rows, planner will seq-scan anyway"
    elif rows < MIN_ROWS or speedup < MIN_SPEEDUP:
        verdict = "skip: table too small / filter too weak, scan is cheaper than index maintenance"
    else:
        verdict = "index"
    return {"columns": order, "rows_touched": touched, "fraction": fraction,
            "speedup": speedup, "verdict": verdict}


def parse_pairs(items):
    out = {}
    for it in items:
        if ":" not in it:
            raise ValueError(f"expected column:selectivity, got {it!r}")
        c, s = it.rsplit(":", 1)
        out[c] = float(s)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--rows", type=float, help="approximate table row count")
    ap.add_argument("--col", action="append", metavar="NAME:SEL",
                    help="WHERE column and its selectivity (fraction of rows that match); repeatable")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.rows or not a.col:
        ap.error("--rows and at least one --col NAME:SEL are required")
    r = estimate(a.rows, parse_pairs(a.col))
    if a.json:
        print(json.dumps(r, indent=2))
        return
    print(f"rows               {a.rows:,.0f}")
    print(f"index on           ({', '.join(r['columns'])})")
    print(f"rows touched       ~{r['rows_touched']:,.0f}  ({r['fraction']:.1%} of table)")
    print(f"est. speedup       {r['speedup']:,.0f}x")
    print(r["verdict"])


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = estimate(1_000_000, {"customer_id": 0.001, "status": 0.02})
    assert r["verdict"] == "index" and abs(r["rows_touched"] - 20) < 1e-6, r
    assert r["columns"] == ["customer_id", "status"], r
    assert estimate(1_000_000, {"status": 0.4})["verdict"].startswith("skip")
    assert estimate(500, {"id": 0.01})["verdict"].startswith("skip")
    try:
        estimate(100, {"x": 1.5})
    except ValueError:
        pass
    else:
        raise AssertionError("bad selectivity not rejected")
    print("self-test ok")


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

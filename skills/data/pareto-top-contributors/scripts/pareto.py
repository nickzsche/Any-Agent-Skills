#!/usr/bin/env python3
"""Pareto analysis: which few items make up most of the total."""
import argparse
import csv
import json
import sys


def pareto(items, threshold=80.0):
    if not items:
        raise ValueError("no items")
    for k, v in items:
        if v < 0:
            raise ValueError(f"negative value for {k}")
    total = sum(v for _, v in items)
    if total == 0:
        raise ValueError("total is zero")
    ordered = sorted(items, key=lambda kv: kv[1], reverse=True)
    out, cum = [], 0.0
    for k, v in ordered:
        share = v / total * 100.0
        cum += share
        out.append({"name": k, "value": v, "share_pct": share, "cum_pct": cum})
    cut = next((i + 1 for i, r in enumerate(out) if r["cum_pct"] >= threshold), len(out))
    return {"total": total, "items": out, "vital_few_count": cut,
            "vital_few_share": out[cut - 1]["cum_pct"]}


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [(r[0], float(r[1])) for r in csv.reader(f) if r]


def report(r):
    print(f"total              {r['total']:g}")
    print(f"items              {len(r['items'])}")
    print(f"vital few          {r['vital_few_count']} of {len(r['items'])} "
          f"items make {r['vital_few_share']:.1f} %")
    print(f"{'item':<24}{'value':>12}{'share':>9}{'cum':>9}")
    for i, it in enumerate(r["items"], 1):
        mark = "*" if i <= r["vital_few_count"] else " "
        print(f"{it['name'][:23]:<24}{it['value']:>12g}{it['share_pct']:>8.1f}%{it['cum_pct']:>8.1f}% {mark}")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = pareto([("a", 50), ("b", 30), ("c", 10), ("d", 5), ("e", 5)])
    assert r["vital_few_count"] == 2 and abs(r["vital_few_share"] - 80) < 1e-9, r
    r = pareto([("a", 1), ("b", 1)])
    assert r["vital_few_count"] == 2, r
    for bad in ([], [("a", 0)], [("a", -1)]):
        try:
            pareto(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad} not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--csv", help="two-column CSV: name,value")
    ap.add_argument("--pairs", help="inline a:1,b:2,...")
    ap.add_argument("--threshold", type=float, default=80.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.csv:
        items = read_csv(a.csv)
    elif a.pairs:
        items = [(p.rsplit(":", 1)[0], float(p.rsplit(":", 1)[1])) for p in a.pairs.split(",")]
    else:
        ap.error("--csv or --pairs required")
    r = pareto(items, a.threshold)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(r)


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

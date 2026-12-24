#!/usr/bin/env python3
"""Item difficulty (p) and point-biserial discrimination for a test question.

Input CSV: header `student,correct,total` where correct is 1/0 on the item and
total is the student's score on the whole test (item excluded or included,
just be consistent).

Usage: python3 item_stats.py --csv examples/items.csv [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def item_stats(rows: list[dict]) -> dict:
    correct = [int(r["correct"]) for r in rows]
    total = [float(r["total"]) for r in rows]
    n = len(rows)
    if n < 2:
        raise ValueError("need at least two students")
    if any(c not in (0, 1) for c in correct):
        raise ValueError("correct must be 0 or 1")
    p = sum(correct) / n
    q = 1 - p
    mean_t = sum(total) / n
    var_t = sum((t - mean_t) ** 2 for t in total) / (n - 1)
    if p in (0.0, 1.0) or var_t == 0:
        rpbis = 0.0
    else:
        # point-biserial = (mean_total_correct - mean_total_wrong) / s_total * sqrt(p*q)
        m1 = sum(t for t, c in zip(total, correct) if c) / (n * p)
        m0 = sum(t for t, c in zip(total, correct) if not c) / (n * q)
        rpbis = (m1 - m0) / math.sqrt(var_t) * math.sqrt(p * q)
    flags = []
    if p >= 0.95:
        flags.append("too easy (p >= 0.95)")
    if p <= 0.20:
        flags.append("too hard (p <= 0.20)")
    if rpbis < 0.10:
        flags.append("weak discrimination (< 0.10)")
    if rpbis < 0:
        flags.append("negative discrimination: strong students miss it — check the key")
    return {
        "n": n,
        "p": p,
        "point_biserial": rpbis,
        "flags": flags,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    with open(a.csv, newline="") as f:
        rows = list(csv.DictReader(f))
    try:
        r = item_stats(rows)
    except (ValueError, KeyError, ZeroDivisionError) as e:
        raise SystemExit(f"bad input: {e}")
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Item analysis ({r['n']} students)")
    print(f"difficulty p          {r['p']:.2f}")
    print(f"point-biserial        {r['point_biserial']:.2f}")
    print("verdict               " + ("; ".join(r["flags"]) if r["flags"] else "looks fine"))
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = [dict(correct=str(c), total=str(t)) for c, t in [
        (1, 90), (1, 85), (1, 80), (0, 70), (1, 75), (0, 60), (0, 55), (0, 50), (0, 65), (1, 95),
    ]]
    r = item_stats(rows)
    assert r["n"] == 10 and abs(r["p"] - 0.5) < 1e-9
    # Compute by hand: mean correct=85, wrong=60, s_total sample -> compare
    total = [float(x["total"]) for x in rows]
    m = sum(total) / 10
    s = math.sqrt(sum((t - m) ** 2 for t in total) / 9)
    expect = (85 - 60) / s * 0.5
    assert abs(r["point_biserial"] - expect) < 1e-9, (r, expect)
    assert r["flags"] == [], r
    # Negative: strong students miss
    neg = [dict(correct=str(c), total=str(t)) for c, t in [(0, 95), (0, 90), (1, 50), (1, 55)]]
    assert item_stats(neg)["point_biserial"] < 0
    assert any("negative" in f for f in item_stats(neg)["flags"])
    # All correct
    allc = [dict(correct="1", total=str(t)) for t in (50, 60, 70)]
    assert item_stats(allc)["p"] == 1.0 and any("too easy" in f for f in item_stats(allc)["flags"])
    for bad in ([dict(correct="1", total="50")], [dict(correct="2", total="50"), dict(correct="0", total="40")]):
        try:
            item_stats(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

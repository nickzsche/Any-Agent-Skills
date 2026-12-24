#!/usr/bin/env python3
"""Score how well two sets of free-text answers agree (inter-rater agreement).

Usage: python3 kappa.py --rater-a A.txt --rater-b B.txt [--labels yes,no,unsure] [--json]

Both files have one label per line (same order, same items). Reports raw
agreement, Cohen's kappa and the confusion matrix. Kappa corrects for the
agreement you would get by chance; two raters who each say "yes" 95 % of the
time will agree ~90 % by luck and that is not real agreement.

Does not handle weighted categories, more than two raters (use Fleiss) or
missing ratings — a line that is not in --labels raises SystemExit.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter


def kappa(a: list[str], b: list[str]) -> dict:
    if len(a) != len(b):
        raise ValueError("raters rated different item counts")
    if not a:
        raise ValueError("no items")
    n = len(a)
    labels = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[l] / n) * (cb[l] / n) for l in labels)
    k = (po - pe) / (1 - pe) if pe < 1 else 1.0
    matrix: dict[str, dict[str, int]] = {l: {m: 0 for m in labels} for l in labels}
    for x, y in zip(a, b):
        matrix[x][y] += 1
    return {"n": n, "agreement": po, "kappa": k, "labels": labels, "matrix": matrix}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rater-a", required=True)
    ap.add_argument("--rater-b", required=True)
    ap.add_argument("--labels", default=None, help="comma-separated allowed labels")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    ra = [l.strip() for l in open(a.rater_a, encoding="utf-8") if l.strip()]
    rb = [l.strip() for l in open(a.rater_b, encoding="utf-8") if l.strip()]
    if a.labels:
        allowed = set(a.labels.split(","))
        bad = (set(ra) | set(rb)) - allowed
        if bad:
            raise SystemExit(f"labels outside --labels: {sorted(bad)}")
    r = kappa(ra, rb)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Items rated       {r['n']}")
    print(f"Raw agreement     {r['agreement']:.1%}")
    print(f"Cohen's kappa     {r['kappa']:.3f}")
    print("Confusion matrix (rows = rater A, cols = rater B)")
    labels = r["labels"]
    print("      " + "".join(f"{l:>8}" for l in labels))
    for l in labels:
        print(f"{l:>6}" + "".join(f"{r['matrix'][l][m]:>8}" for m in labels))
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = kappa(["yes", "yes", "no", "no"], ["yes", "yes", "no", "no"])
    assert r["agreement"] == 1.0 and abs(r["kappa"] - 1.0) < 1e-12
    r = kappa(["yes"] * 10, ["yes"] * 9 + ["no"])
    assert r["kappa"] == 0.0, r  # pe == 1: all chance, kappa undefined -> report 0
    r = kappa(["yes", "no", "yes", "no"], ["yes", "no", "no", "yes"])
    assert r["agreement"] == 0.5 and abs(r["kappa"]) < 1e-12, r
    r = kappa(["yes", "yes", "no", "no"], ["yes", "no", "no", "no"])
    assert 0 < r["kappa"] < 1, r
    try:
        kappa(["yes"], [])
    except ValueError:
        pass
    else:
        raise AssertionError("length mismatch must raise")
    print("kappa self-test ok")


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

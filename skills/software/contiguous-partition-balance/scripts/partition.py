#!/usr/bin/env python3
"""Find the best split of a list of integers into k contiguous chunks with near-equal sums.

Usage: python3 partition.py --k 3 12 8 5 9 14 7 10 [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json
from itertools import combinations


def best_split(items: list[int], k: int) -> dict:
    n = len(items)
    if k <= 0 or k > n:
        raise ValueError("k must be between 1 and the number of items")
    best: dict | None = None
    for cuts in combinations(range(1, n), k - 1):
        bounds = (0,) + cuts + (n,)
        parts = [items[a:b] for a, b in zip(bounds, bounds[1:])]
        sums = [sum(p) for p in parts]
        spread = max(sums) - min(sums)
        if best is None or spread < best["spread"]:
            best = {"parts": parts, "sums": sums, "spread": spread}
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int)
    ap.add_argument("items", nargs="*", type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    if not a.k or not a.items:
        raise SystemExit("--k and at least one item are required")
    try:
        r = best_split(a.items, a.k)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r))
        return 0
    for i, (p, s) in enumerate(zip(r["parts"], r["sums"]), 1):
        print(f"part {i}: {p} = {s}")
    print(f"spread {r['spread']}")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = best_split([4, 7, 2, 9, 5, 8], 3)
    assert r["spread"] == 2 and r["sums"] == [11, 11, 13], r
    assert best_split([12, 8, 5, 9, 14, 7, 10], 3)["sums"] == [25, 23, 17]
    assert best_split([5, 5], 1)["spread"] == 0
    assert best_split([1, 2, 3], 3)["parts"] == [[1], [2], [3]]
    try:
        best_split([1], 2)
        raise AssertionError("k > n accepted")
    except ValueError:
        pass
    print("partition self-test ok")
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

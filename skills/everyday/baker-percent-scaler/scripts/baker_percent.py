#!/usr/bin/env python3
"""Scale or back-calculate a bread or cake recipe from baker's percentages.

Usage:
  python3 baker_percent.py --flour-g 500 --pct 60 --pct 2 --pct 1 --names water salt yeast
  python3 baker_percent.py --flour-g 500 --pct 60 --pct 2 --pct 1 --names water salt yeast --json
  python3 baker_percent.py --from-recipe 500 300 10 5 --names flour water salt yeast
  python3 baker_percent.py --self-test

Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import json
import sys


def grams(flour_g: float, pcts: list[float]) -> list[float]:
    if flour_g <= 0:
        raise ValueError("flour weight must be > 0")
    if any(p < 0 for p in pcts):
        raise ValueError("percentages must be >= 0")
    return [round(flour_g * p / 100, 1) for p in pcts]


def to_percent(weights: list[float]) -> list[float]:
    flour = weights[0]
    if flour <= 0:
        raise ValueError("the first weight (flour) must be > 0")
    return [round(w / flour * 100, 1) for w in weights]


def render_rows(names: list[str], pcts: list[float], weights: list[float]) -> str:
    w = max(len(n) for n in names)
    lines = [f"  {'ingredient':<{w}}   %     grams"]
    for n, p, g in zip(names, pcts, weights):
        lines.append(f"  {n:<{w}}  {p:5.1f}  {g:8.1f}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    g = grams(500, [100, 60, 2, 1])
    assert g == [500, 300, 10, 5], g
    assert to_percent([500, 300, 10, 5]) == [100, 60, 2, 1]
    # scaling a known recipe: 1 kg flour doubles every weight
    assert grams(1000, [60]) == [600]
    assert to_percent([400, 260, 8]) == [100, 65, 2]
    for bad in (lambda: grams(0, [60]), lambda: grams(500, [-1]), lambda: to_percent([0, 300])):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("baker_percent: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--flour-g", type=float, help="total flour weight to scale to")
    ap.add_argument("--pct", type=float, action="append", default=[], help="ingredient % of flour weight (flour itself is 100)")
    ap.add_argument("--from-recipe", nargs="+", type=float, help="weights with flour first; prints baker's percentages")
    ap.add_argument("--names", nargs="+", help="ingredient names in the same order as --pct / --from-recipe")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    names = a.names or []
    try:
        if a.from_recipe:
            pcts = to_percent(a.from_recipe)
            weights = a.from_recipe
            names = names or [f"item{i+1}" for i in range(len(weights))]
            if len(names) != len(weights):
                print("error: --names count must match the weights", file=sys.stderr)
                return 2
        elif a.flour_g and a.pct:
            pcts = [100] + a.pct
            weights = grams(a.flour_g, pcts)
            names = names or [f"item{i+1}" for i in range(len(weights))]
            if len(names) != len(weights):
                print("error: --names count must be one more than --pct (flour first)", file=sys.stderr)
                return 2
        else:
            ap.error("give --flour-g with --pct, or --from-recipe")
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps([{"ingredient": n, "pct": p, "grams": w} for n, p, w in zip(names, pcts, weights)], indent=2))
    else:
        print(render_rows(names, pcts, weights))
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

#!/usr/bin/env python3
"""Cost of a stat array under a point-buy system (D&D-style, variable cost per score).

Usage:
  python3 point_buy.py --budget 27 --score 15 --score 15 --score 14 --score 10 --score 8 --score 8
  python3 point_buy.py --budget 27 --min 8 --max 15 --cost 8=0 --cost 9=1 --cost 10=2 --cost 11=3 --cost 12=4 --cost 13=5 --cost 14=7 --cost 15=9 --score 15 --score 15 --score 14 --score 10 --score 8 --score 8
  python3 point_buy.py --self-test

Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import sys

# Standard 27-point buy (D&D 2014): 8-15 before racial bonuses
DEFAULT_COST = {8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9}


def cost_of(scores: list[int], cost: dict[int, int]) -> int:
    return sum(cost[s] for s in scores)


def validate(scores: list[int], budget: int, cost: dict[int, int]) -> None:
    if budget < 0:
        raise ValueError("budget must be >= 0")
    for s in scores:
        if s not in cost:
            raise ValueError(f"score {s} is outside the allowed range {min(cost)}-{max(cost)}")


def compute(scores: list[int], budget: int, cost: dict[int, int]) -> dict:
    validate(scores, budget, cost)
    spent = cost_of(scores, cost)
    return {"scores": scores, "spent": spent, "budget": budget, "remaining": budget - spent,
            "over": max(spent - budget, 0), "valid": spent <= budget}


def render(r: dict) -> str:
    mods = " ".join(f"{(s - 10) // 2:+d}".replace("+0", "±0") for s in r["scores"])
    lines = [
        f"Array:      {' '.join(map(str, r['scores']))}",
        f"Modifiers:  {mods}",
        f"Spent:      {r['spent']} of {r['budget']} points",
    ]
    if r["valid"]:
        lines.append(f"Legal build, {r['remaining']} points unspent.")
    else:
        lines.append(f"ILLEGAL: {r['over']} points over budget.")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = compute([15, 15, 14, 10, 8, 8], 27, DEFAULT_COST)
    assert r["spent"] == 27 and r["valid"], r
    assert compute([15, 15, 15, 15, 8, 8], 27, DEFAULT_COST)["over"] == 9
    assert compute([10, 10, 10, 10, 10, 10], 27, DEFAULT_COST)["remaining"] == 15
    try:
        compute([16, 10, 10, 10, 10, 10], 27, DEFAULT_COST)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    print("point_buy: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--budget", type=int, default=27)
    ap.add_argument("--score", type=int, action="append", default=[], help="ability score (repeatable)")
    ap.add_argument("--cost", action="append", default=[], help="score=points override, e.g. 14=7 (repeatable)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.score:
        ap.error("at least one --score is required")
    cost = dict(DEFAULT_COST)
    for c in a.cost:
        k, _, v = c.partition("=")
        if not v:
            print(f"error: --cost expects score=points, got {c!r}", file=sys.stderr)
            return 2
        cost[int(k)] = int(v)
    try:
        r = compute(a.score, a.budget, cost)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    import json
    print(json.dumps(r, indent=2) if a.json else render(r))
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

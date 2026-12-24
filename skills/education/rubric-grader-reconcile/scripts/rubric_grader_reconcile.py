#!/usr/bin/env python3
"""Normalise rubric scores from graders who used different scales or were too harsh/lenient.

Usage:
  python3 rubric_grader_reconcile.py --scores "student1:4,5,3;student2:3,4,2" --max 5
  python3 rubric_grader_reconcile.py --self-test

Input: semicolon-separated students, each with comma-separated criterion scores from two or
more graders side by side (grader1 criteria, then grader2 criteria...). Prints per-student mean,
spread, and a z-score-style adjustment against the grader's own mean.
Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from statistics import mean, pstdev


def parse(spec: str, graders: int, criteria: int) -> dict[str, list[list[int]]]:
    out: dict[str, list[list[int]]] = {}
    for part in spec.split(";"):
        name, _, nums = part.partition(":")
        try:
            vals = [int(x) for x in nums.split(",")]
        except ValueError as e:
            raise ValueError(f"bad number in {part!r}") from e
        if len(vals) != graders * criteria:
            raise ValueError(f"{name}: expected {graders * criteria} scores, got {len(vals)}")
        out[name] = [vals[i * criteria:(i + 1) * criteria] for i in range(graders)]
    if not out:
        raise ValueError("no students given")
    return out


def reconcile(scores: dict[str, list[list[int]]]) -> dict[str, dict]:
    """Per student: mean, spread, and each grader's mean bias (grader mean minus overall mean)."""
    g_means = [mean(c for s in scores.values() for c in s[g]) for g in range(len(next(iter(scores.values()))))]
    overall = mean(g_means)
    out = {}
    for name, per_grader in scores.items():
        adj = [mean(g) - (g_means[i] - overall) for i, g in enumerate(per_grader)]
        out[name] = {
            "mean": round(mean(mean(g) for g in per_grader), 2),
            "spread": round(max(mean(g) for g in per_grader) - min(mean(g) for g in per_grader), 2),
            "adjusted": round(mean(adj), 2),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scores", help="name:c1,c2,...;name2:...")
    ap.add_argument("--graders", type=int, default=2)
    ap.add_argument("--criteria", type=int, default=3)
    ap.add_argument("--max", type=float, default=5, help="max score per criterion (for range check)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.scores:
        ap.error("--scores is required")
    try:
        s = parse(args.scores, args.graders, args.criteria)
        if any(c < 0 or c > args.max for per in s.values() for g in per for c in g):
            raise ValueError(f"scores must be between 0 and {args.max}")
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    res = reconcile(s)
    print(f"{'student':<16}{'mean':>7}{'spread':>9}{'adjusted':>10}")
    for name, r in res.items():
        print(f"{name:<16}{r['mean']:>7}{r['spread']:>9}{r['adjusted']:>10}")
    worst = max(res, key=lambda k: res[k]["spread"])
    if res[worst]["spread"] >= 1:
        print(f"FLAG: {worst} spread {res[worst]['spread']} >= 1.0, consider a third grader")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    # Two graders, three criteria. Grader 1 is harsh (all 1 lower).
    s = {"a": [[4, 4, 4], [3, 3, 3]], "b": [[2, 2, 2], [1, 1, 1]]}
    r = reconcile(s)
    assert r["a"]["mean"] == 3.5 and r["a"]["spread"] == 1.0, r
    # Adjustment should pull both students by the same grader bias -> adjusted equals mean of means
    assert r["a"]["adjusted"] == 3.5 and r["b"]["adjusted"] == 1.5, r
    assert parse("x:4,5,3,4", 2, 2) == {"x": [[4, 5], [3, 4]]}
    assert parse("x:4,5,3,4;y:1,1,1,1", 2, 2)["y"] == [[1, 1], [1, 1]]
    for bad in ("", "x:1,2", "x:a,b", "x:1,2,3,4,5"):
        try:
            parse(bad, 2, 2)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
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

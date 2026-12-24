#!/usr/bin/env python3
"""Rank a list of options against weighted criteria (weighted scoring matrix).

Usage:
  python3 weighted_score.py --options "A,B,C" --weights "price=3,speed=2,support=1" \
      --scores "A:price=2,speed=5,support=4" "B:price=5,speed=3,support=2" "C:price=4,speed=4,support=3"
  python3 weighted_score.py --self-test

Scores are 1-5 (5 best). Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import sys


def parse_kv(s: str, cast=float) -> dict:
    out = {}
    for part in s.split(","):
        if "=" not in part:
            raise ValueError(f"expected key=value in '{part}'")
        k, v = part.split("=", 1)
        out[k.strip()] = cast(v)
    return out


def rank(options: list[str], weights: dict, scores: dict) -> list[tuple[str, float, dict]]:
    total_w = sum(weights.values())
    if total_w <= 0:
        raise ValueError("weights must sum to a positive number")
    rows = []
    for opt in options:
        sc = scores[opt]
        missing = set(weights) - set(sc)
        if missing:
            raise ValueError(f"option '{opt}' missing scores for: {', '.join(sorted(missing))}")
        for k, v in sc.items():
            if not 1 <= v <= 5:
                raise ValueError(f"option '{opt}' criterion '{k}' score {v} outside 1-5")
        weighted = {k: sc[k] * weights[k] for k in weights}
        rows.append((opt, sum(weighted.values()) / total_w, weighted))
    return sorted(rows, key=lambda r: -r[1])


def render(rows, weights) -> str:
    crits = list(weights)
    lines = ["Rank  Option      Total  " + "  ".join(f"{c[:8]:>8}" for c in crits) + "  (raw scores 1-5)"]
    for i, (opt, total, _) in enumerate(rows, 1):
        raw = rows_score[opt]
        lines.append(f"{i:>4}  {opt[:10]:<10}  {total:5.2f}  " + "  ".join(f"{raw[c]:>8g}" for c in crits))
    lines.append("Weights: " + ", ".join(f"{k}={weights[k]:g}" for k in crits))
    return "\n".join(lines)


rows_score: dict = {}


def main() -> int:
    global rows_score
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--options", help="comma-separated option names")
    ap.add_argument("--weights", help="comma-separated criterion=weight")
    ap.add_argument("--scores", nargs="+", help="one Option:criterion=score,... per option")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        opts = ["A", "B", "C"]
        w = {"price": 3, "speed": 2, "support": 1}
        sc = {"A": {"price": 2, "speed": 5, "support": 4}, "B": {"price": 5, "speed": 3, "support": 2},
              "C": {"price": 4, "speed": 4, "support": 5}}
        rows = rank(opts, w, sc)
        assert [r[0] for r in rows] == ["C", "B", "A"], rows
        assert abs(rows[0][1] - (12 + 8 + 5) / 6) < 1e-9
        assert abs(rows[1][1] - (15 + 6 + 2) / 6) < 1e-9
        assert abs(rows[2][1] - (6 + 10 + 4) / 6) < 1e-9
        for bad in (lambda: rank(["A"], w, {"A": {"price": 2}}),
                    lambda: rank(["A"], {"price": 0}, {"A": {"price": 2}}),
                    lambda: rank(["A"], w, {"A": {"price": 9, "speed": 1, "support": 1}})):
            try:
                bad()
            except ValueError:
                pass
            else:
                raise AssertionError("expected ValueError")
        print("weighted_score: self-test passed")
        return 0
    if not (a.options and a.weights and a.scores):
        ap.error("--options, --weights and --scores are required")
    try:
        opts = [o.strip() for o in a.options.split(",")]
        w = parse_kv(a.weights)
        sc = {}
        for item in a.scores:
            name, rest = item.split(":", 1)
            sc[name.strip()] = parse_kv(rest, int)
        rows = rank(opts, w, sc)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    rows_score = sc
    print(render(rows, w))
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

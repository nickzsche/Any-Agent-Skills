#!/usr/bin/env python3
"""Exact probabilities for sums of dice.

Usage:
  python3 dice_exact.py "3d6+2" [--at-least 12,14] [--table] [--json]
  python3 dice_exact.py --self-test

Fraction arithmetic throughout; values are rounded only when printed.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from fractions import Fraction

TERM = re.compile(r"^\s*([+-]?)\s*(\d*)[dD](\d*)\s*$")
CONST = re.compile(r"^\s*([+-]?)\s*(\d+)\s*$")
REJECT = re.compile(r"(kh|kl|k\d|drop|explode|reroll|!|\^)", re.I)


def parse(expr: str) -> tuple[list[tuple[int, int, int]], int]:
    """Return ([(sign, count, sides), ...], constant)."""
    if REJECT.search(expr):
        raise ValueError(
            "unsupported mechanic in %r: only plain sums of dice (NdS + N + - N) are exact here"
            % expr
        )
    terms: list[tuple[int, int, int]] = []
    const = 0
    for raw in expr.replace(" ", "").split("+"):
        if not raw:
            continue
        # a '-' inside a chunk splits further (e.g. "1d4-1")
        parts = re.findall(r"[+-]?[^+-]+", raw)
        for part in parts:
            m = TERM.match(part)
            if m:
                sign = -1 if m.group(1) == "-" else 1
                count = int(m.group(2) or 1)
                sides = int(m.group(3) or 6)
                if sides < 1 or count < 1:
                    raise ValueError(f"bad dice terms: {part!r}")
                terms.append((sign, count, sides))
                continue
            m = CONST.match(part)
            if m:
                const += (-1 if m.group(1) == "-" else 1) * int(m.group(2))
                continue
            raise ValueError(f"cannot parse term {part!r}")
    if not terms and const == 0:
        raise ValueError(f"no dice or constant in {expr!r}")
    return terms, const


def distribution(expr: str) -> dict[int, Fraction]:
    terms, const = parse(expr)
    dist: dict[int, Fraction] = {0: Fraction(1)}
    for sign, count, sides in terms:
        face: dict[int, Fraction] = {sign * v: Fraction(1, sides) for v in range(1, sides + 1)}
        for _ in range(count):
            nxt: dict[int, Fraction] = {}
            for a, pa in dist.items():
                for b, pb in face.items():
                    nxt[a + b] = nxt.get(a + b, Fraction(0)) + pa * pb
            dist = nxt
    if const:
        dist = {k + const: v for k, v in dist.items()}
    total = sum(dist.values())
    assert total == 1, f"distribution does not sum to 1 ({total})"
    return dict(sorted(dist.items()))


def stats(dist: dict[int, Fraction]):
    mean = sum(Fraction(k) * p for k, p in dist.items())
    var = sum(p * (Fraction(k) - mean) ** 2 for k, p in dist.items())
    std = math.sqrt(float(var))
    cum = Fraction(0)
    quantiles = {}
    for target in (0.05, 0.5, 0.95):
        cum = Fraction(0)
        for k, p in dist.items():
            cum += p
            if cum >= target:
                quantiles[target] = k
                break
    return float(mean), std, quantiles


def tail(dist: dict[int, Fraction], threshold: int) -> Fraction:
    return sum((p for k, p in dist.items() if k >= threshold), Fraction(0))


def print_table(dist: dict[int, Fraction]) -> None:
    print(f"{'value':<6} {'count':<7} {'prob':<9} cum(<=)")
    cum = Fraction(0)
    denom = dist[next(iter(dist))]
    for k, p in dist.items():
        cum += p
        print(f"{k:<6} {int(p / denom):<7} {float(p):<9.4f} {float(cum):.4f}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("expr", nargs="?")
    ap.add_argument("--at-least", default="")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.expr:
        ap.error("give a dice expression, e.g. \"3d6+2\"")

    try:
        dist = distribution(args.expr)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    mean, std, quant = stats(dist)
    thresholds = [int(t) for t in args.at_least.split(",") if t.strip()]

    if args.json:
        print(json.dumps({
            "expression": args.expr,
            "mean": mean,
            "std": round(std, 4),
            "distribution": {str(k): float(p) for k, p in dist.items()},
            "at_least": {str(t): float(tail(dist, t)) for t in thresholds},
        }, indent=2))
        return 0

    if args.table:
        print_table(dist)
    print(f"expression : {args.expr}")
    print(f"outcomes   : {min(dist)}..{max(dist)}  ({len(dist)} values)")
    print(f"mean       : {mean:.2f}")
    print(f"std dev    : {std:.3f}")
    for t in thresholds:
        p = tail(dist, t)
        print(f"P(>={t})    : {float(p):.4f}  (exact {p})  ~1 in {1 / float(p):.2f}" if p else
              f"P(>={t})    : 0")
    q = quant
    print(f"p5 / p50 / p95 : {q[0.05]} / {q[0.5]} / {q[0.95]}")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    d = distribution("2d6")
    assert len(d) == 11 and min(d) == 2 and max(d) == 12
    assert d[7] == Fraction(6, 36), d[7]
    assert sum(d.values()) == 1
    assert tail(d, 10) == Fraction(6, 36), tail(d, 10)
    mean, std, quant = stats(d)
    assert abs(mean - 7.0) < 1e-9, mean
    assert quant[0.5] == 7

    d20 = distribution("d20")
    assert len(d20) == 20 and d20[1] == Fraction(1, 20) and d20[20] == Fraction(1, 20)

    combo = distribution("2d6+1d4")
    assert min(combo) == 3 and max(combo) == 16 and sum(combo.values()) == 1
    assert abs(stats(combo)[0] - 9.5) < 1e-9
    assert tail(combo, 10) == Fraction(1, 2), tail(combo, 10)

    three = distribution("3d6+2")
    assert min(three) == 5 and max(three) == 20
    assert abs(stats(three)[0] - 12.5) < 1e-9

    assert distribution("4d6-2")[2] == Fraction(1, 1296)

    for bad in ("4d6kh3", "2d6!", "0d6", "2d0", "abc"):
        try:
            distribution(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad!r} should have been rejected")

    print("self-test ok")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except OSError as e:
        raise SystemExit(_file_error(e))

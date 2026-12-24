#!/usr/bin/env python3
"""Probability of drawing at least one copy of a target card within N draws.

Usage:
  python3 card_draw_probability.py --deck 52 --targets 4 --draws 7
  python3 card_draw_probability.py --deck 60 --targets 15 --draws 10
  python3 card_draw_probability.py --self-test

Hypergeometric complement: P(at least one) = 1 - C(deck-targets, draws) / C(deck, draws).
Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from math import comb


def at_least_one(deck: int, targets: int, draws: int) -> float:
    if draws >= deck - targets + 1 or targets == 0 or draws == 0:
        return 0.0 if targets == 0 or draws == 0 else 1.0
    return 1 - comb(deck - targets, draws) / comb(deck, draws)


def exactly(deck: int, targets: int, draws: int, k: int) -> float:
    if k < 0 or k > targets or draws - k > deck - targets:
        return 0.0
    return comb(targets, k) * comb(deck - targets, draws - k) / comb(deck, draws)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deck", type=int, help="cards in deck")
    ap.add_argument("--targets", type=int, help="copies of the target card")
    ap.add_argument("--draws", type=int, help="cards drawn without replacement")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.deck is None or args.targets is None or args.draws is None:
        ap.error("--deck, --targets and --draws are required")
    if args.deck < 1 or args.targets < 0 or args.draws < 0 or args.targets > args.deck or args.draws > args.deck:
        print("error: need 1 <= deck, 0 <= targets <= deck, 0 <= draws <= deck", file=sys.stderr)
        return 2
    p = at_least_one(args.deck, args.targets, args.draws)
    print(f"P(at least one of {args.targets} targets in {args.draws} draws from {args.deck}): {p:.4f} ({p:.1%})")
    if args.draws <= 12 and args.targets <= 12:
        print("P(exactly k):", "  ".join(f"k={k}:{exactly(args.deck, args.targets, args.draws, k):.3f}"
                                         for k in range(0, min(args.targets, args.draws) + 1)))
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(at_least_one(52, 4, 7) - 0.4496) < 0.001, at_least_one(52, 4, 7)
    assert at_least_one(52, 4, 0) == 0.0
    assert at_least_one(52, 0, 7) == 0.0
    assert at_least_one(10, 4, 7) == 1.0  # drawing 7 of 10 with 4 targets guarantees one
    assert abs(exactly(52, 4, 7, 1) - 0.3669) < 0.001
    assert exactly(52, 4, 7, 5) == 0.0
    assert abs(sum(exactly(52, 4, 7, k) for k in range(5)) - 1.0) < 1e-9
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

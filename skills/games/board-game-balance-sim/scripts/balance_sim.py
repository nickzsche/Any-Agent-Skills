#!/usr/bin/env python3
"""Simulate two simplified board-game factions and report balance."""
import argparse
import json
import random


def parse_power(s):
    try:
        vals = [float(x) for x in s.split(",")]
    except ValueError:
        raise ValueError(f"power must be numbers, got {s!r}")
    if not vals or any(v < 0 for v in vals):
        raise ValueError("power values must be >= 0")
    return vals


def simulate(a, b, games=20000, noise=1.0, seed=None):
    if len(a) != len(b):
        raise ValueError("both factions need the same number of rounds")
    rng = random.Random(seed)
    a_wins = margin_sum = 0
    for _ in range(games):
        margin = 0.0
        for pa, pb in zip(a, b):
            margin += pa - pb + rng.gauss(0, noise)
        if margin > 0:
            a_wins += 1
        margin_sum += margin
    return {"a_win_pct": a_wins / games * 100.0,
            "b_win_pct": 100.0 - a_wins / games * 100.0,
            "avg_margin": margin_sum / games}


def verdict(r):
    if 45 <= r["a_win_pct"] <= 55:
        return "balanced"
    if 55 < r["a_win_pct"] <= 60 or 40 <= r["a_win_pct"] < 45:
        return "watch"
    return "A dominant" if r["a_win_pct"] > 60 else "B dominant"


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = simulate([5, 5, 5], [5, 5, 5], 20000, 1.0, 1)
    assert abs(r["a_win_pct"] - 50) < 2, r
    r = simulate([9, 9, 9], [1, 1, 1], 20000, 1.0, 1)
    assert r["a_win_pct"] > 90, r
    try:
        simulate([1, 2], [1, 2, 3])
    except ValueError:
        pass
    else:
        raise AssertionError("unequal rounds not rejected")
    try:
        parse_power("5,-1")
    except ValueError:
        pass
    else:
        raise AssertionError("negative power not rejected")
    print("self-test ok")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--a-power", type=parse_power)
    p.add_argument("--b-power", type=parse_power)
    p.add_argument("--noise", type=float, default=1.0)
    p.add_argument("--games", type=int, default=20000)
    p.add_argument("--seed", type=int)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if not a.a_power or not a.b_power:
        p.error("--a-power and --b-power are required")
    if a.noise <= 0 or a.games <= 0:
        p.error("--noise and --games must be > 0")
    r = simulate(a.a_power, a.b_power, a.games, a.noise, a.seed)
    if a.json:
        print(json.dumps({**r, "verdict": verdict(r)}, indent=2))
        return
    print(f"Faction A (ramp) vs B (rush), {a.games} games, noise {a.noise}")
    print(f"A wins {r['a_win_pct']:.1f} %   B wins {r['b_win_pct']:.1f} %   avg margin {r['avg_margin']:+.1f}")
    print("verdict: " + verdict(r))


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

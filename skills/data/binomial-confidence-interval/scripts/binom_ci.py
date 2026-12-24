#!/usr/bin/env python3
"""Wilson-score confidence interval for a proportion (e.g. survey "yes" rate).

Usage: python3 binom_ci.py --successes 87 --trials 200 [--confidence 0.95] [--json]
"""
from __future__ import annotations

import argparse
import json
import math


def wilson(successes: int, trials: int, confidence: float = 0.95) -> dict:
    if trials <= 0:
        raise ValueError("trials must be positive")
    if not 0 <= successes <= trials:
        raise ValueError("successes must be between 0 and trials")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    # Two-sided z via inverse-normal approximation (Abramowitz & Stegun 26.2.23)
    p = 1 - (1 - confidence) / 2
    t = math.sqrt(-2 * math.log(1 - p))
    z = t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (
        1 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t ** 3
    )
    phat = successes / trials
    denom = 1 + z * z / trials
    center = (phat + z * z / (2 * trials)) / denom
    half = z * math.sqrt(phat * (1 - phat) / trials + z * z / (4 * trials * trials)) / denom
    return {
        "successes": successes,
        "trials": trials,
        "p_hat": phat,
        "confidence": confidence,
        "low": max(0.0, center - half),
        "high": min(1.0, center + half),
        "margin_of_error": (high_ := min(1.0, center + half)) - phat,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--successes", type=int, required=True)
    ap.add_argument("--trials", type=int, required=True)
    ap.add_argument("--confidence", type=float, default=0.95)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = wilson(a.successes, a.trials, a.confidence)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    pct = lambda x: f"{x * 100:.1f}%"
    print(f"Proportion estimate ({r['confidence']:.0%} Wilson interval)")
    print(f"successes        {r['successes']} / {r['trials']}")
    print(f"point estimate   {pct(r['p_hat'])}")
    print(f"interval         {pct(r['low'])} – {pct(r['high'])}")
    print(f"margin of error  ±{pct(r['margin_of_error'])} (upper side)")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = wilson(87, 200)
    assert abs(r["p_hat"] - 0.435) < 1e-9
    assert abs(r["low"] - 0.3681) < 0.001 and abs(r["high"] - 0.5043) < 0.001, r
    # Zero successes must still give a non-zero upper bound (unlike normal approx).
    z = wilson(0, 50)
    assert z["low"] == 0.0 and 0.07 < z["high"] < 0.08, z  # upper bound non-zero
    # 95% z should be ~1.96
    n, z = 100, 1.959964
    expect_hi = (0.5 + z * z / (2 * n) + z * math.sqrt(0.25 / n + z * z / (4 * n * n))) / (1 + z * z / n)
    assert abs(wilson(50, 100)["high"] - expect_hi) < 1e-4
    for bad in ((-1, 10), (11, 10), (5, 0)):
        try:
            wilson(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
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

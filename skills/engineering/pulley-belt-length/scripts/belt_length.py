#!/usr/bin/env python3
"""Open belt length around two pulleys (classic crossed-belt-free formula).

Usage: python3 belt_length.py --big-mm 120 --small-mm 40 --center-mm 300 [--json]
"""
from __future__ import annotations

import argparse
import json
import math


def belt_length(big_d: float, small_d: float, center: float) -> dict:
    for name, v in (("big", big_d), ("small", small_d), ("center", center)):
        if v <= 0:
            raise ValueError(f"{name} must be positive")
    if center <= big_d / 2 + small_d / 2:
        raise ValueError("pulley centre distance is shorter than the sum of radii")
    r_big, r_small = big_d / 2, small_d / 2
    # Exact open-belt formula
    alpha = math.asin((r_big - r_small) / center)  # wrap angle offset
    length = 2 * center * math.cos(alpha) + math.pi * (r_big + r_small) + 2 * alpha * (r_big - r_small)
    ratio = big_d / small_d
    return {
        "belt_length_mm": length,
        "big_wrap_deg": math.degrees(math.pi + 2 * alpha),
        "small_wrap_deg": math.degrees(math.pi - 2 * alpha),
        "speed_ratio": ratio,
        "length_per_turn_mm": length,  # belt travels its full length per output turn
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--big-mm", type=float, required=True, help="large pulley pitch diameter")
    ap.add_argument("--small-mm", type=float, required=True, help="small pulley pitch diameter")
    ap.add_argument("--center-mm", type=float, required=True, help="centre distance")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = belt_length(a.big_mm, a.small_mm, a.center_mm)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Open belt, {a.big_mm:g} mm / {a.small_mm:g} mm pulleys, {a.center_mm:g} mm apart")
    print(f"belt length      {r['belt_length_mm']:.1f} mm")
    print(f"speed ratio      {r['speed_ratio']:.2f}:1")
    print(f"wrap big/small   {r['big_wrap_deg']:.1f}° / {r['small_wrap_deg']:.1f}°")
    if r["small_wrap_deg"] < 120:
        print("warning: small-pulley wrap below 120° — add a tensioner idler")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = belt_length(120, 40, 300)
    # Equal pulleys: L = 2C + πD
    eq = belt_length(100, 100, 300)
    assert abs(eq["belt_length_mm"] - (600 + math.pi * 100)) < 1e-6
    assert abs(eq["big_wrap_deg"] - 180) < 1e-9
    assert abs(r["belt_length_mm"] - 856.67) < 0.01, r
    assert r["small_wrap_deg"] < 180 < r["big_wrap_deg"]
    try:
        belt_length(120, 40, 50)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for short centre distance")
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

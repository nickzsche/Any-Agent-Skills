#!/usr/bin/env python3
"""Convert between Pt100 RTD resistance (ohms) and temperature (Celsius).

Usage: python3 pt100.py --ohms 109.73 | --celsius 26 [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json
import math

R0 = 100.0
A, B, C = 3.9083e-3, -5.775e-7, -4.183e-12  # Callendar-Van Dusen (IEC 60751)


def r_at(t: float) -> float:
    if t >= 0:
        return R0 * (1 + A * t + B * t * t)
    return R0 * (1 + A * t + B * t * t + C * (t - 100) * t ** 3)


def t_at(r: float) -> float:
    if r < 18.52 or r > 390.48:  # -200 C .. +850 C
        raise ValueError(f"{r} ohm is outside the Pt100 range (-200..850 C)")
    if r >= R0:
        return (-A + math.sqrt(A * A - 4 * B * (1 - r / R0))) / (2 * B)
    t = 0.0  # Newton iteration for the cubic branch below 0 C
    for _ in range(20):
        f = r_at(t) - r
        t -= f / (R0 * (A + 2 * B * t + 4 * C * (t - 100) * t ** 3 + C * t ** 3))
    return t


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ohms", type=float)
    g.add_argument("--celsius", type=float)
    g.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    try:
        res = ({"ohms": r_at(a.celsius), "celsius": a.celsius} if a.celsius is not None
               else {"ohms": a.ohms, "celsius": t_at(a.ohms)})
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps({k: round(v, 4) for k, v in res.items()}))
    else:
        print(f"{res['ohms']:.2f} ohm = {res['celsius']:.2f} C")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(r_at(0) - 100) < 1e-9
    assert abs(r_at(100) - 138.51) < 0.01
    assert abs(r_at(-10) - 96.09) < 0.01
    for t in (-40, -10, 0, 26, 100, 400):
        assert abs(t_at(r_at(t)) - t) < 1e-6, t
    try:
        t_at(10)
        raise AssertionError("out-of-range accepted")
    except ValueError:
        pass
    print("pt100 self-test ok")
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

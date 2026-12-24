#!/usr/bin/env python3
"""Estimate whether a plate heat sink can keep a component below its max junction temperature.

Usage:
  python3 heatsink_thermal.py --power 12 --tmax 85 --tamb 40 --area 0.01 --height 0.03 --fins 10
  python3 heatsink_thermal.py --self-test

Natural-convection plate fin model (simplified). Exit 0 normally, 1 when the estimate exceeds
Tmax, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys


def h_natural(d_t: float, height: float) -> float:
    """Simplified vertical-plate natural convection coefficient, W/m^2K (air)."""
    if d_t <= 0:
        return 0.0
    return 1.42 * (d_t / height) ** 0.25


def resistance(power: float, area: float, height: float, fins: int, tamb: float) -> tuple[float, float]:
    """Return (R_sink Kelvin/W, surface temperature C) by iterating h with the surface delta."""
    a_eff = area * (1 + 2 * fins)  # both fin faces plus base
    t_s = tamb + 50.0  # initial guess
    for _ in range(50):
        h = h_natural(t_s - tamb, height)
        q = h * a_eff * (t_s - tamb)
        t_new = tamb + power / (h * a_eff) if h * a_eff else tamb
        t_s = 0.5 * t_s + 0.5 * t_new
    r = 1.0 / (h_natural(t_s - tamb, height) * a_eff) if a_eff else float("inf")
    return r, t_s


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--power", type=float, help="heat to dissipate in W")
    ap.add_argument("--tmax", type=float, help="max component temperature C")
    ap.add_argument("--tamb", type=float, default=25.0, help="ambient temperature C")
    ap.add_argument("--area", type=float, help="base plate area in m^2")
    ap.add_argument("--height", type=float, help="fin height in m")
    ap.add_argument("--fins", type=int, help="number of fins")
    ap.add_argument("--r-jc", type=float, default=0.0, help="junction-to-case thermal resistance C/W")
    ap.add_argument("--r-interface", type=float, default=0.5, help="case-to-sink interface C/W (thermal pad)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.power is None or args.tmax is None or args.area is None or args.height is None or args.fins is None:
        ap.error("--power, --tmax, --area, --height and --fins are required")
    for name in ("power", "area", "height"):
        if getattr(args, name) <= 0:
            print(f"error: --{name} must be > 0", file=sys.stderr)
            return 2
    if args.fins < 0 or args.tamb >= args.tmax:
        print("error: --fins must be >= 0 and --tamb must be below --tmax", file=sys.stderr)
        return 2
    r_sink, t_s = resistance(args.power, args.area, args.height, args.fins, args.tamb)
    t_j = t_s + args.power * (args.r_jc + args.r_interface)
    print(f"Heat sink resistance: {r_sink:.2f} C/W")
    print(f"Sink surface temperature: {t_s:.1f} C")
    print(f"Estimated component temperature: {t_j:.1f} C (limit {args.tmax:.0f} C)")
    margin = args.tmax - t_j
    print(f"Margin: {margin:+.1f} C")
    if margin < 0:
        print("FAIL: add fins, area, or airflow")
        return 1
    print("OK" if margin >= 10 else "TIGHT: margin under 10 C, verify with a thermocouple")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    # Compare two sinks: more fins -> lower resistance and lower surface temperature.
    r1, t1 = resistance(10, 0.01, 0.03, 5, 25)
    r2, t2 = resistance(10, 0.01, 0.03, 15, 25)
    assert r2 < r1 and t2 < t1, (r1, r2, t1, t2)
    # Doubling power more than doubles the surface rise (radiation ignored, h grows with dT)
    _, t_a = resistance(5, 0.01, 0.03, 10, 25)
    _, t_b = resistance(10, 0.01, 0.03, 10, 25)
    assert (t_b - 25) > 1.5 * (t_a - 25), (t_a, t_b)
    assert h_natural(0, 0.03) == 0.0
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

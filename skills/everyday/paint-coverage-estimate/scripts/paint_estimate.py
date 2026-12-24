#!/usr/bin/env python3
"""Estimate paint needed for a room from dimensions and openings.

Usage:
  python3 paint_estimate.py --length 4.5 --width 3.6 --height 2.6 --doors 1 --windows 1
  python3 paint_estimate.py --length 4.5 --width 3.6 --height 2.6 --ceiling
  python3 paint_estimate.py --self-test
"""
from __future__ import annotations

import argparse
import math
import sys

DOOR_AREA = 1.7   # m^2 per standard door
WINDOW_AREA = 1.4  # m^2 per standard window


def estimate(length: float, width: float, height: float, doors: float = 0, windows: float = 0,
             coats: int = 2, coverage: float = 10.0, waste: float = 0.1, ceiling: bool = False) -> dict:
    if min(length, width, height) <= 0 or coats < 1 or coverage <= 0 or waste < 0:
        raise ValueError("dimensions/coats/coverage must be positive, waste >= 0")
    net = 2 * (length + width) * height - doors * DOOR_AREA - windows * WINDOW_AREA
    if net <= 0:
        raise ValueError("net wall area <= 0; openings exceed wall area")
    area = net + (length * width if ceiling else 0.0)
    liters = area * coats * (1 + waste) / coverage
    return {"wall_area": net, "ceiling_area": length * width if ceiling else 0.0,
            "painted_area": area, "coats": coats, "coverage": coverage, "waste": waste,
            "liters": liters, "buy_liters": math.ceil(liters)}


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = estimate(4.5, 3.6, 2.6, doors=1, windows=1)
    wall = 2 * (4.5 + 3.6) * 2.6 - 1.7 - 1.4
    assert abs(r["wall_area"] - wall) < 1e-9, r
    assert abs(r["liters"] - wall * 2 * 1.1 / 10) < 1e-9, r
    assert r["buy_liters"] == math.ceil(wall * 2 * 1.1 / 10)
    rc = estimate(4.5, 3.6, 2.6, ceiling=True)
    assert abs(rc["painted_area"] - (2 * 8.1 * 2.6 + 4.5 * 3.6)) < 1e-9
    r1 = estimate(3, 3, 2.5, coats=1, coverage=10, waste=0)
    assert abs(r1["liters"] - 30 / 10) < 1e-9
    for bad in ((0, 3, 2.5), (3, 3, 2.5), (3, 3, 2.5)):
        try:
            if bad == (0, 3, 2.5):
                estimate(*bad)
            elif bad == (3, 3, 2.5):
                estimate(3, 3, 2.5, coats=0)
            else:
                estimate(1, 1, 1, doors=100)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted bad input {bad}")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Estimate paint needed for a room.")
    ap.add_argument("--length", type=float)
    ap.add_argument("--width", type=float)
    ap.add_argument("--height", type=float)
    ap.add_argument("--doors", type=float, default=0)
    ap.add_argument("--windows", type=float, default=0)
    ap.add_argument("--coats", type=int, default=2)
    ap.add_argument("--coverage", type=float, default=10.0, help="m^2 per liter per coat")
    ap.add_argument("--waste", type=float, default=0.1)
    ap.add_argument("--ceiling", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if None in (a.length, a.width, a.height):
        ap.error("--length, --width and --height are required")
    try:
        r = estimate(a.length, a.width, a.height, a.doors, a.windows, a.coats, a.coverage, a.waste, a.ceiling)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"wall area        {r['wall_area']:.2f} m^2 (openings deducted)")
    if r["ceiling_area"]:
        print(f"ceiling area     {r['ceiling_area']:.2f} m^2")
    print(f"painted area     {r['painted_area']:.2f} m^2")
    print(f"coats            {r['coats']}  (coverage {r['coverage']:g} m^2/L, waste {r['waste'] * 100:g}%)")
    print(f"paint needed     {r['liters']:.2f} L  -> buy {r['buy_liters']} L")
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

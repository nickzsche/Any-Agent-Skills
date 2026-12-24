#!/usr/bin/env python3
"""Estimate fuel, tolls and per-person cost for a road trip.

Usage:
  python3 fuel_trip.py --km 420 --l-per-100km 6.5 --price 44.5 [--passengers 2] [--tolls 300] [--currency TRY]
  python3 fuel_trip.py --self-test

Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import sys


def compute(km: float, l_per_100: float, price: float, tolls: float = 0, passengers: int = 1) -> dict:
    if km < 0 or l_per_100 < 0 or price < 0 or tolls < 0 or passengers < 1:
        raise ValueError("distances, prices and tolls must be >= 0, passengers >= 1")
    liters = km / 100 * l_per_100
    fuel = liters * price
    total = fuel + tolls
    return {"liters": liters, "fuel": fuel, "tolls": tolls, "total": total, "per_person": total / passengers}


def render(r: dict, passengers: int, cur: str) -> str:
    return "\n".join([
        f"Fuel needed:   {r['liters']:.1f} L",
        f"Fuel cost:     {r['fuel']:,.2f} {cur}",
        f"Tolls:         {r['tolls']:,.2f} {cur}",
        f"Trip total:    {r['total']:,.2f} {cur}",
        f"Per person ({passengers}): {r['per_person']:,.2f} {cur}",
    ])


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = compute(420, 6.5, 44.5, 300, 2)
    assert abs(r["liters"] - 27.3) < 1e-9
    assert abs(r["fuel"] - 1214.85) < 1e-9
    assert abs(r["total"] - 1514.85) < 1e-9
    assert abs(r["per_person"] - 757.425) < 1e-9
    assert compute(100, 5, 20)["total"] == 100
    for bad in (lambda: compute(-1, 5, 20), lambda: compute(10, 5, 20, passengers=0)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("fuel_trip: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--km", type=float)
    ap.add_argument("--l-per-100km", type=float)
    ap.add_argument("--price", type=float, help="fuel price per litre")
    ap.add_argument("--tolls", type=float, default=0)
    ap.add_argument("--passengers", type=int, default=1)
    ap.add_argument("--currency", default="TRY")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.km is None or a.l_per_100km is None or a.price is None:
        ap.error("--km, --l-per-100km and --price are required")
    try:
        print(render(compute(a.km, a.l_per_100km, a.price, a.tolls, a.passengers), a.passengers, a.currency))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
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

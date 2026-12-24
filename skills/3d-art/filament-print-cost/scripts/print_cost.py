#!/usr/bin/env python3
"""Estimate 3D-print filament use, print time and cost for a model.

Usage:
  python3 print_cost.py --grams 120 --hours 4.5 [--spool-grams 1000 --spool-price 20]
                        [--power-w 120 --kwh-price 0.3] [--json]
  python3 print_cost.py --self-test

grams      filament the slicer reports for the model
hours      print time the slicer reports
Material presets adjust the default price if --spool-price is omitted.
"""
from __future__ import annotations

import argparse
import json
import sys

# default 1 kg spool price in currency units (rough, user-adjustable)
SPOOL_PRICE = {"pla": 20, "petg": 24, "abs": 22, "tpu": 35, "pa": 45, "wood": 28}
DENSITY = {"pla": 1.24, "petg": 1.27, "abs": 1.04, "tpu": 1.21, "pa": 1.15, "wood": 1.2}


def cost(grams: float, hours: float, spool_grams: float, spool_price: float,
         power_w: float, kwh_price: float, material: str) -> dict:
    if grams < 0 or hours < 0 or spool_grams <= 0 or spool_price < 0:
        raise ValueError("grams/hours >= 0, spool-grams > 0, spool-price >= 0")
    if material not in SPOOL_PRICE:
        raise ValueError(f"unknown material '{material}'; choose from {sorted(SPOOL_PRICE)}")
    fil = grams / spool_grams * spool_price
    kwh = power_w / 1000 * hours
    energy = kwh * kwh_price
    return {"filament_cost": round(fil, 3), "energy_kwh": round(kwh, 3),
            "energy_cost": round(energy, 3), "total": round(fil + energy, 3),
            "spool_fraction_pct": round(grams / spool_grams * 100, 2)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--grams", type=float)
    ap.add_argument("--hours", type=float)
    ap.add_argument("--material", default="pla", choices=sorted(SPOOL_PRICE))
    ap.add_argument("--spool-grams", type=float, default=1000)
    ap.add_argument("--spool-price", type=float)
    ap.add_argument("--power-w", type=float, default=120)
    ap.add_argument("--kwh-price", type=float, default=0.30)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        r = cost(100, 10, 1000, 20, 120, 0.3, "pla")
        assert r["filament_cost"] == 2 and r["energy_kwh"] == 1.2 and r["energy_cost"] == 0.36, r
        assert r["total"] == 2.36 and r["spool_fraction_pct"] == 10.0, r
        r = cost(0, 0, 1000, 20, 120, 0.3, "pla")
        assert r["total"] == 0, r
        assert cost(100, 0, 1000, SPOOL_PRICE["tpu"], 120, 0.3, "tpu")["filament_cost"] == 3.5
        print("self-test ok")
        return 0

    if args.grams is None or args.hours is None:
        ap.error("--grams and --hours are required")
    price = args.spool_price if args.spool_price is not None else SPOOL_PRICE[args.material]
    try:
        r = cost(args.grams, args.hours, args.spool_grams, price, args.power_w, args.kwh_price, args.material)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Filament   {r['spool_fraction_pct']}% of spool  -> {r['filament_cost']:.2f}")
    print(f"Energy     {r['energy_kwh']} kWh          -> {r['energy_cost']:.2f}")
    print(f"Total                          {r['total']:.2f}")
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

#!/usr/bin/env python3
"""Compare the cost of keeping a car versus replacing it.

Usage: python3 keep_or_replace.py --repair 2400 --annual-fuel-old 2200 --annual-fuel-new 1500
       --new-price 18000 --old-resale 4000 --years 3 [--old-remaining-value 1000] [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json


def compare(repair: float, fuel_old: float, fuel_new: float, new_price: float,
            resale: float, years: int, old_value_after: float = 0.0) -> dict:
    if years <= 0:
        raise ValueError("years must be positive")
    keep = repair + fuel_old * years - old_value_after
    replace = new_price - resale + fuel_new * years
    return {
        "keep_cost": round(keep, 2),
        "replace_cost": round(replace, 2),
        "difference": round(replace - keep, 2),
        "cheaper": "keep" if keep <= replace else "replace",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    for name in ("repair", "annual-fuel-old", "annual-fuel-new", "new-price", "old-resale", "years"):
        ap.add_argument(f"--{name}", type=float)
    ap.add_argument("--old-remaining-value", type=float, default=0.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    req = (a.repair, a.annual_fuel_old, a.annual_fuel_new, a.new_price, a.old_resale, a.years)
    if None in req:
        raise SystemExit("--repair, --annual-fuel-old, --annual-fuel-new, --new-price, --old-resale and --years are required")
    try:
        r = compare(a.repair, a.annual_fuel_old, a.annual_fuel_new, a.new_price,
                    a.old_resale, int(a.years), a.old_remaining_value)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"keep:    {r['keep_cost']}")
    print(f"replace: {r['replace_cost']}")
    print(f"{r['cheaper']} is cheaper by {abs(r['difference'])}")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = compare(2400, 2200, 1500, 18000, 4000, 3, 1000)
    assert r["keep_cost"] == 8000.0 and r["replace_cost"] == 18500.0, r
    assert r["cheaper"] == "keep" and r["difference"] == 10500.0
    assert compare(9000, 3000, 1000, 10000, 6000, 5)["cheaper"] == "replace"
    try:
        compare(0, 0, 0, 0, 0, 0)
        raise AssertionError("years 0 accepted")
    except ValueError:
        pass
    print("keep or replace self-test ok")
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

#!/usr/bin/env python3
"""Estimate rainwater harvested from a roof and how long a tank lasts.

Usage: python3 catchment.py --roof-m2 100 --rain-mm 650 --daily-l 120 [--runoff 0.8] [--filter 0.9]
                          [--tank-l 5000] [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json


def yield_litres(roof_m2: float, rain_mm: float, runoff: float = 0.8, filt: float = 0.9) -> float:
    for name, v in (("roof area", roof_m2), ("rainfall", rain_mm)):
        if v < 0:
            raise ValueError(f"{name} must be >= 0")
    for name, v in (("runoff", runoff), ("filter", filt)):
        if not 0 < v <= 1:
            raise ValueError(f"{name} coefficient must be in (0, 1]")
    return roof_m2 * rain_mm * runoff * filt  # 1 mm on 1 m2 = 1 L


def report(roof_m2, rain_mm, daily_l, runoff=0.8, filt=0.9, tank_l=None) -> dict:
    if daily_l <= 0:
        raise ValueError("daily use must be positive")
    annual = yield_litres(roof_m2, rain_mm, runoff, filt)
    r = {
        "annual_litres": round(annual, 1),
        "average_daily_litres": round(annual / 365, 1),
        "covers_daily_use": annual / 365 >= daily_l,
        "coverage_pct": round(100 * annual / 365 / daily_l, 1),
        "required_roof_m2": round(daily_l * 365 / (rain_mm * runoff * filt), 1),
    }
    if tank_l:
        if tank_l <= 0:
            raise ValueError("tank size must be positive")
        r["tank_days_at_use"] = round(tank_l / daily_l, 1)
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--roof-m2", type=float)
    ap.add_argument("--rain-mm", type=float, help="annual rainfall")
    ap.add_argument("--daily-l", type=float, help="average daily water use")
    ap.add_argument("--runoff", type=float, default=0.8, help="roof runoff coefficient, default 0.8")
    ap.add_argument("--filter", type=float, default=0.9, help="first-flush/filter efficiency, default 0.9")
    ap.add_argument("--tank-l", type=float)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    if None in (a.roof_m2, a.rain_mm, a.daily_l):
        raise SystemExit("--roof-m2, --rain-mm and --daily-l are required")
    try:
        r = report(a.roof_m2, a.rain_mm, a.daily_l, a.runoff, a.filter, a.tank_l)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"annual yield {r['annual_litres']} L  (average {r['average_daily_litres']} L/day)")
    print(f"daily use {a.daily_l:g} L -> covers {r['coverage_pct']}%; roof needed for full coverage {r['required_roof_m2']} m2")
    if "tank_days_at_use" in r:
        print(f"tank {a.tank_l:g} L lasts {r['tank_days_at_use']} days at this use")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(yield_litres(1, 1) - 0.72) < 1e-9  # 1 mm on 1 m2 = 1 L before losses
    r = report(100, 650, 120)
    assert r["annual_litres"] == 46800.0 and r["average_daily_litres"] == 128.2, r
    assert r["covers_daily_use"]
    assert report(100, 650, 120, tank_l=6000)["tank_days_at_use"] == 50.0
    assert not report(100, 650, 500)["covers_daily_use"]
    try:
        yield_litres(10, 10, runoff=1.5)
        raise AssertionError("bad runoff accepted")
    except ValueError:
        pass
    print("catchment self-test ok")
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

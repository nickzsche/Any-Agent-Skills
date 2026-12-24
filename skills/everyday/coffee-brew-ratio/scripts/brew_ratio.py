#!/usr/bin/env python3
"""Scale a coffee brew recipe to a target yield, or check a recipe's brew ratio.

Usage:
  python3 brew_ratio.py --method pour-over --cups 2 [--cup-ml 250] [--ratio 1:16] [--dose-g 15] [--json]
  python3 brew_ratio.py --self-test
"""
from __future__ import annotations

import argparse
import json

DEFAULTS = {  # ratio water:coffee, typical cup ml
    "espresso": (2.0, 40),
    "pour-over": (16.0, 250),
    "french-press": (14.0, 250),
    "cold-brew": (8.0, 250),
    "moka-pot": (10.0, 60),
}


def parse_ratio(s: str) -> float:
    a, _, b = s.partition(":")
    if not b:
        return float(a)
    return float(b) / float(a)


def brew(method: str, cups: int, cup_ml: float | None, ratio: float | None, dose_g: float | None) -> dict:
    if cups <= 0:
        raise ValueError("cups must be > 0")
    d_ratio, d_cup = DEFAULTS[method]
    r = ratio if ratio is not None else d_ratio
    c = cup_ml if cup_ml is not None else d_cup
    if r <= 0 or c <= 0:
        raise ValueError("ratio and cup size must be > 0")
    if dose_g is not None:
        if dose_g <= 0:
            raise ValueError("dose-g must be > 0")
        water = round(dose_g * r, 1)
        return {"method": method, "water_g": water, "coffee_g": dose_g, "ratio": r,
                "cups": round(water / c, 1), "strength": round(1 / r * 100, 2)}
    water = round(cups * c, 1)
    dose = round(water / r, 1)
    return {"method": method, "water_g": water, "coffee_g": dose, "ratio": r,
            "cups": cups, "strength": round(1 / r * 100, 2)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=sorted(DEFAULTS))
    ap.add_argument("--cups", type=int)
    ap.add_argument("--cup-ml", type=float)
    ap.add_argument("--ratio", help="water:coffee, e.g. 1:15 or 15")
    ap.add_argument("--dose-g", type=float, help="scale from a fixed coffee dose instead of cups")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert parse_ratio("1:16") == 16.0 and parse_ratio("15") == 15.0
        r = brew("pour-over", 2, None, None, None)
        assert r["water_g"] == 500 and r["coffee_g"] == 31.2, r
        d = brew("espresso", 1, None, None, dose_g=18)
        assert d["water_g"] == 36.0 and d["cups"] == 0.9, d
        f = brew("french-press", 1, 350, None, None)
        assert f["water_g"] == 350 and f["coffee_g"] == 25.0, f
        try:
            brew("pour-over", 0, None, None, None)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    if not a.method or a.cups is None:
        ap.error("pass --method and --cups")
    r = brew(a.method, a.cups, a.cup_ml, parse_ratio(a.ratio) if a.ratio else None, a.dose_g)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Brew recipe: {r['method']}")
    print(f"coffee           {r['coffee_g']} g")
    print(f"water            {r['water_g']} g")
    print(f"ratio            1:{r['ratio']:g}")
    print(f"cups             {r['cups']}")
    print(f"dissolved solids ~{r['strength']}% (strength indicator)")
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

#!/usr/bin/env python3
"""Estimate texel density (pixels per cm) for a 3D asset and suggest resolution.

Usage:
  python3 texel_density.py --pixels 2048 --width-cm 100
  python3 texel_density.py --pixels 2048 --width-cm 60 --height-cm 40 --target 10
  python3 texel_density.py --self-test
"""
from __future__ import annotations

import argparse
import math
import sys


def next_pow2(n: float) -> int:
    if n <= 1:
        return 1
    return 1 << math.ceil(math.log2(n))


def rating(d: float) -> str:
    if d < 5:
        return "very low (background only)"
    if d < 10:
        return "low (distant props)"
    if d < 25:
        return "typical (props, environment)"
    if d < 50:
        return "high (hero props, close-ups)"
    return "overkill (wastes VRAM)"


def calc(pixels: int, width_cm: float, height_cm: float | None = None, target: float = 10.0) -> dict:
    if pixels <= 0 or width_cm <= 0:
        raise ValueError("pixels and width-cm must be positive")
    largest = max(width_cm, height_cm or width_cm)
    density = pixels / largest
    rec_pixels = next_pow2(largest * target)
    return {"density": density, "px_per_m": density * 100, "largest_cm": largest,
            "rating": rating(density), "target": target, "recommended_pixels": rec_pixels}


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = calc(2048, 100)
    assert abs(r["density"] - 20.48) < 1e-9 and r["px_per_m"] == 20.48 * 100
    assert "typical" in r["rating"]
    assert next_pow2(1024) == 1024 and next_pow2(1500) == 2048 and next_pow2(0.5) == 1
    r2 = calc(1024, 200)
    assert abs(r2["density"] - 5.12) < 1e-9 and "low" in r2["rating"]
    r3 = calc(4096, 50)
    assert "overkill" in r3["rating"]
    try:
        calc(0, 10)
    except ValueError:
        pass
    else:
        raise AssertionError("zero pixels accepted")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Estimate texel density and suggest texture size.")
    ap.add_argument("--pixels", type=int, required=False)
    ap.add_argument("--width-cm", type=float)
    ap.add_argument("--height-cm", type=float)
    ap.add_argument("--target", type=float, default=10.0, help="target density in px/cm (default 10)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.pixels or not a.width_cm:
        ap.error("--pixels and --width-cm are required")
    r = calc(a.pixels, a.width_cm, a.height_cm, a.target)
    print(f"largest face     {r['largest_cm']:g} cm")
    print(f"texture          {a.pixels} px")
    print(f"density          {r['density']:.2f} px/cm  ({r['px_per_m']:.0f} px/m)")
    print(f"rating           {r['rating']}")
    print(f"for target {r['target']:g} px/cm  use {r['recommended_pixels']} px")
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

#!/usr/bin/env python3
"""Estimate 3D print time from layer count, per-layer path lengths and speeds.

Usage:
  python3 print_time_estimate.py --height 120 --layer 0.2 --perimeter-mm 480 --infill-mm 1500
  python3 print_time_estimate.py --self-test

Model: layers = ceil(height / layer); per layer = travel + perimeter/speed + infill/infill_speed
(speeds in mm/s); plus retractions * 0.08 s and a flat 5 min for heat-up and cool-down.
Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import math
import sys


def estimate(height: float, layer: float, perimeter: float, infill: float, speed: float,
             infill_speed: float, travel: float, retractions: int) -> dict:
    n = max(1, math.ceil(height / layer - 1e-9))
    per_layer = travel + perimeter / speed + infill / infill_speed
    total_s = n * per_layer + retractions * 0.08 + 300
    return {"layers": n, "hours": total_s / 3600, "minutes": total_s / 60}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--height", type=float, help="model height mm")
    ap.add_argument("--layer", type=float, default=0.2, help="layer height mm")
    ap.add_argument("--perimeter-mm", type=float, default=0, help="perimeter length per layer mm")
    ap.add_argument("--infill-mm", type=float, default=0, help="infill length per layer mm")
    ap.add_argument("--speed", type=float, default=60, help="perimeter speed mm/s")
    ap.add_argument("--infill-speed", type=float, default=80, help="infill speed mm/s")
    ap.add_argument("--travel", type=float, default=4, help="travel seconds per layer")
    ap.add_argument("--retractions", type=int, default=0, help="total retraction count")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.height is None:
        ap.error("--height is required")
    for name in ("height", "layer", "speed", "infill_speed"):
        if getattr(args, name) <= 0:
            print(f"error: --{name.replace('_', '-')} must be > 0", file=sys.stderr)
            return 2
    if min(args.perimeter_mm, args.infill_mm, args.travel, args.retractions) < 0:
        print("error: lengths and counts must be >= 0", file=sys.stderr)
        return 2
    e = estimate(args.height, args.layer, args.perimeter_mm, args.infill_mm, args.speed,
                 args.infill_speed, args.travel, args.retractions)
    print(f"Layers: {e['layers']}")
    print(f"Estimated print time: {e['hours']:.2f} h ({e['minutes']:.0f} min)")
    if e["hours"] > 12:
        print("NOTE: over 12 h; consider splitting the model or raising layer height")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    e = estimate(120, 0.2, 480, 1500, 60, 80, 4, 0)
    assert e["layers"] == 600, e
    # 480/60 + 1500/80 + 4 = 8 + 18.75 + 4 = 30.75 s/layer -> 600*30.75 + 300 = 18750 s
    assert abs(e["minutes"] - 312.5) < 0.01, e
    # Thicker layers -> fewer layers -> less time at the same per-layer path
    assert estimate(120, 0.28, 480, 1500, 60, 80, 4, 0)["hours"] < e["hours"]
    # Floating point: 120/0.2 is 599.9999 in binary; the epsilon keeps it at 600, not 601
    assert estimate(0.3, 0.1, 0, 0, 60, 80, 0, 0)["layers"] == 3
    # No path at all: only the flat 5 minutes
    assert estimate(1, 1, 0, 0, 60, 80, 0, 0)["minutes"] == 5.0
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

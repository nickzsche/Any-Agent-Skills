#!/usr/bin/env python3
"""Estimate PCB trace current capacity from IPC-2221 (external vs internal layers).

Usage:
  python3 trace_current.py --width 0.5 --thickness 1 --temp-rise 10
  python3 trace_current.py --width 0.5 --thickness 1 --layer internal --json
  python3 trace_current.py --current 3 --thickness 1 --temp-rise 20   # solve width
  python3 trace_current.py --self-test

Units: width mm, thickness oz/ft², temp-rise °C, current A. Exit 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import sys

OZ_TO_MM = 0.035
# IPC-2221 constants are fitted with area in mil²; convert mm² -> mil² (1 mil = 0.0254 mm)
MM2_TO_MIL2 = 1 / (0.0254 ** 2)


def area_mil2(width: float, thickness_oz: float) -> float:
    return width * thickness_oz * OZ_TO_MM * MM2_TO_MIL2


def current(width: float, thickness_oz: float, dT: float, internal: bool) -> float:
    # IPC-2221: I = k * dT^0.44 * A^0.725, k=0.048 (external), 0.024 (internal), A in mil²
    k = 0.024 if internal else 0.048
    return k * dT ** 0.44 * area_mil2(width, thickness_oz) ** 0.725


def width_for(amps: float, thickness_oz: float, dT: float, internal: bool) -> float:
    k = 0.024 if internal else 0.048
    A_mil2 = (amps / (k * dT ** 0.44)) ** (1 / 0.725)
    return A_mil2 / (thickness_oz * OZ_TO_MM * MM2_TO_MIL2)


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=float, help="trace width in mm")
    ap.add_argument("--thickness", type=float, help="copper oz/ft² (1 = 35 µm)")
    ap.add_argument("--temp-rise", type=float, default=10, help="allowed temperature rise °C")
    ap.add_argument("--layer", choices=["external", "internal"], default="external")
    ap.add_argument("--current", type=float, help="solve for width carrying this current")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert abs(current(0.5, 1, 10, False) - 1.45) < 0.03, current(0.5, 1, 10, False)
        assert abs(width_for(3, 1, 20, False) - 0.90) < 0.05, width_for(3, 1, 20, False)
        assert current(0.5, 1, 10, True) < current(0.5, 1, 10, False)
        print("trace_current: self-test passed")
        return 0

    if a.thickness is None:
        ap.error("--thickness is required")
    if a.width is not None and a.current is not None:
        ap.error("give --width or --current, not both")
    if a.current is None and a.width is None:
        ap.error("give --width (to get current) or --current (to get width)")

    try:
        if a.thickness <= 0 or a.temp_rise <= 0:
            raise ValueError("thickness and temp-rise must be > 0")
        internal = a.layer == "internal"
        if a.current is not None:
            if a.current <= 0:
                raise ValueError("current must be > 0")
            w = width_for(a.current, a.thickness, a.temp_rise, internal)
            r = {"solved": "width_mm", "width_mm": round(w, 3), "current_A": a.current}
        else:
            width = a.width if a.width is not None else 0.0
            if width <= 0:
                raise ValueError("width must be > 0")
            i = current(width, a.thickness, a.temp_rise, internal)
            r = {"solved": "current_A", "width_mm": width, "current_A": round(i, 2)}
        r.update(layer=a.layer, thickness_oz=a.thickness, temp_rise_C=a.temp_rise)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"layer        {r['layer']}")
        print(f"width        {r['width_mm']} mm")
        print(f"thickness    {r['thickness_oz']} oz")
        print(f"temp_rise    {r['temp_rise_C']} °C")
        print(f"current      {r['current_A']} A")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(run())
    except OSError as e:
        raise SystemExit(_file_error(e))

#!/usr/bin/env python3
"""Generate a CSS clamp() for fluid type between two viewport widths.

Usage: python3 fluid_type.py --min-vw 360 --max-vw 1440 --min-px 16 --max-px 24 [--root-px 16] [--json]
"""
from __future__ import annotations

import argparse
import json


def clamp(min_vw: float, max_vw: float, min_px: float, max_px: float, root_px: float = 16) -> dict:
    if max_vw <= min_vw:
        raise ValueError("max viewport must be greater than min viewport")
    if max_px < min_px:
        raise ValueError("max font size must be >= min font size")
    if min_px <= 0 or root_px <= 0:
        raise ValueError("font sizes must be positive")
    slope = 100 * (max_px - min_px) / (max_vw - min_vw)  # vw per px of range
    intercept = min_px - slope * min_vw / 100
    return {
        "slope_vw": round(slope, 4),
        "intercept_px": round(intercept, 2),
        "css": f"clamp({min_px:g}px, {intercept:.2f}px + {slope:.2f}vw, {max_px:g}px)",
        "css_rem": f"clamp({min_px / root_px:.3f}rem, {intercept / root_px:.3f}rem + {slope:.2f}vw, {max_px / root_px:.3f}rem)",
        "reaches_max_at_vw": max_vw,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-vw", type=float, required=True, help="smallest viewport supported")
    ap.add_argument("--max-vw", type=float, required=True, help="largest viewport supported")
    ap.add_argument("--min-px", type=float, required=True, help="font size at min viewport")
    ap.add_argument("--max-px", type=float, required=True, help="font size at max viewport")
    ap.add_argument("--root-px", type=float, default=16, help="root font size for the rem variant")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        r = clamp(a.min_vw, a.max_vw, a.min_px, a.max_px, a.root_px)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"font-size: {r['css']};")
    print(f"/* rem variant */ font-size: {r['css_rem']};")
    print(f"slope {r['slope_vw']} vw/px-range, intercept {r['intercept_px']}px; flat below {a.min_vw:g}px and above {a.max_vw:g}px")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = clamp(360, 1440, 16, 24)
    # Linear interpolation check: at 360 -> 16, at 1440 -> 24, at 900 -> 20
    for vw, expect in ((360, 16), (900, 20), (1440, 24)):
        got = r["intercept_px"] + r["slope_vw"] * vw / 100
        assert abs(got - expect) < 0.02, (vw, got, expect)
    assert r["css"] == "clamp(16px, 13.33px + 0.74vw, 24px)", r["css"]
    assert clamp(360, 1440, 16, 16)["slope_vw"] == 0  # no scaling when sizes equal
    for bad in ((1440, 360, 16, 24), (360, 1440, 24, 16), (360, 1440, 0, 24)):
        try:
            clamp(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

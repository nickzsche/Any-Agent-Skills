#!/usr/bin/env python3
"""Estimate image file size at a given pixel count and bits-per-pixel, or the pixel
budget that fits a byte target. Helps decide resolution/format before encoding.

Usage:
  python3 image_size_budget.py --width 1920 --height 1080 [--bpp 0.5] [--target-kb 300]
  python3 image_size_budget.py --self-test

Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import sys

# Typical bits per pixel for photographic content (rough, 8-bit source).
BPP = {"png": 4.0, "lossless-webp": 3.5, "jpeg-q90": 1.5, "jpeg-q75": 0.8, "webp-q80": 0.6, "avif-q50": 0.4}


def size_kb(width: int, height: int, bpp: float) -> float:
    if width <= 0 or height <= 0 or bpp <= 0:
        raise ValueError("width, height and bpp must be positive")
    return width * height * bpp / 8 / 1024


def max_pixels(target_kb: float, bpp: float) -> int:
    if target_kb <= 0 or bpp <= 0:
        raise ValueError("target and bpp must be positive")
    return int(target_kb * 1024 * 8 / bpp)


def render(w, h, bpp, fmt, target) -> str:
    lines = [f"{w}x{h} = {w * h:,} pixels"]
    if fmt:
        lines.append(f"Assumed {fmt} at {bpp:g} bits/pixel")
    lines.append(f"Estimated size: {size_kb(w, h, bpp):,.0f} KB ({size_kb(w, h, bpp) / 1024:.2f} MB)")
    if target is not None:
        px = max_pixels(target, bpp)
        side = int(px ** 0.5)
        lines.append(f"To fit {target:g} KB at {bpp:g} bpp: at most {px:,} pixels (~{side}x{side} square)")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(size_kb(1920, 1080, 0.5) - 126.5625) < 1e-9
    assert max_pixels(300, 0.5) == 4915200
    assert max_pixels(300, 1.0) == 2457600
    try:
        size_kb(0, 10, 1)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    print("image_size_budget: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--bpp", type=float, help="bits per pixel; defaults to --format or 0.5")
    ap.add_argument("--format", choices=sorted(BPP), help="use a typical bpp for this codec/quality")
    ap.add_argument("--target-kb", type=float)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.width is None or a.height is None:
        ap.error("--width and --height are required")
    bpp = a.bpp if a.bpp is not None else BPP.get(a.format, 0.5)
    try:
        print(render(a.width, a.height, bpp, a.format, a.target_kb))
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

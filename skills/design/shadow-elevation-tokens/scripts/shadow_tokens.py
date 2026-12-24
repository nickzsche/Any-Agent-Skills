#!/usr/bin/env python3
"""Generate a consistent box-shadow elevation scale from a base shadow.

Usage:
  python3 shadow_tokens.py --base-y 2 --base-blur 4 --base-alpha 0.15 --levels 5
  python3 shadow_tokens.py --self-test

Each level doubles the offset and blur and scales alpha by 1.25^level, capped at 0.6.
Prints CSS custom properties. Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys


def scale(base_y: float, base_blur: float, base_alpha: float, levels: int) -> list[tuple[int, float, float, float]]:
    if levels < 1 or base_y < 0 or base_blur < 0 or not 0 < base_alpha <= 1:
        raise ValueError("levels >= 1, non-negative offset/blur, alpha in (0, 1]")
    out = []
    for i in range(levels):
        y = base_y * (2 ** i)
        blur = base_blur * (2 ** i)
        alpha = min(round(base_alpha * (1.25 ** i), 3), 0.6)
        out.append((i, y, blur, alpha))
    return out


def css(rows: list[tuple[int, float, float, float]], color: str = "0 0 0") -> str:
    lines = []
    for i, y, blur, alpha in rows:
        lines.append(f"  --shadow-{i}: 0 {y:g}px {blur:g}px rgba({color} / {alpha:g});")
    return ":root {\n" + "\n".join(lines) + "\n}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-y", type=float, default=2)
    ap.add_argument("--base-blur", type=float, default=4)
    ap.add_argument("--base-alpha", type=float, default=0.15)
    ap.add_argument("--levels", type=int, default=5)
    ap.add_argument("--color", default="0 0 0", help="RGB triplet for the shadow color")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    try:
        rows = scale(args.base_y, args.base_blur, args.base_alpha, args.levels)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(css(rows, args.color))
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = scale(2, 4, 0.15, 4)
    assert [r[1] for r in rows] == [2, 4, 8, 16], rows
    assert [r[2] for r in rows] == [4, 8, 16, 32], rows
    assert rows[0][3] == 0.15 and rows[1][3] == 0.188, rows
    assert scale(2, 4, 0.5, 5)[-1][3] == 0.6, "alpha caps at 0.6"
    out = css(scale(1, 2, 0.1, 2))
    assert "--shadow-0: 0 1px 2px rgba(0 0 0 / 0.1);" in out
    assert "--shadow-1: 0 2px 4px rgba(0 0 0 / 0.125);" in out, out
    for bad in ((2, 4, 0.15, 0), (-1, 4, 0.15, 3), (2, 4, 1.5, 3), (2, 4, 0, 3)):
        try:
            scale(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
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

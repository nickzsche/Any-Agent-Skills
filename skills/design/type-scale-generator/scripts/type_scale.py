#!/usr/bin/env python3
"""Generate a modular type scale as CSS custom properties and a reference table.

Usage:
  python3 type_scale.py --base 16 --ratio 1.25 --min -1 --max 4 [--prefix text]
  python3 type_scale.py --self-test

Outputs CSS :root variables (rem + px comment) and the level → size table.
Exit 2 on invalid numbers (ratio <= 1, base <= 0, min > max).
"""
from __future__ import annotations

import argparse
import sys

NAMES = {
    -2: "2xs", -1: "xs", 0: "base", 1: "md", 2: "lg", 3: "xl", 4: "2xl",
    5: "3xl", 6: "4xl", 7: "5xl", 8: "6xl",
}


def line_height(px: float) -> str:
    if px < 20:
        return "1.5"
    if px < 32:
        return "1.35"
    return "1.15"


def compute(base: float, ratio: float, lo: int, hi: int) -> list[dict]:
    if base <= 0 or ratio <= 1 or lo > hi:
        raise ValueError("base > 0, ratio > 1 and min <= max required")
    rows = []
    for level in range(lo, hi + 1):
        px = base * (ratio ** level)
        rem = px / 16.0
        name = NAMES.get(level, f"step-{level}" if level >= 0 else f"step{level}")
        rows.append({"level": level, "name": name, "px": round(px, 2), "rem": round(rem, 3), "lh": line_height(px)})
    return rows


def render(rows: list[dict], prefix: str = "text") -> str:
    lines = [":root {"]
    for r in rows:
        lines.append(f"  --{prefix}-{r['name']}: {r['rem']:.3f}rem;  /* {r['px']:.2f}px, lh {r['lh']} */")
    lines.append("}")
    lines.append("")
    lines.append("level  name    rem       px      line-height")
    for r in rows:
        lines.append(f"{r['level']:>4}  {r['name']:<6}  {r['rem']:>6.3f}rem  {r['px']:>6.2f}  {r['lh']}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = compute(16, 1.25, -1, 4)
    by_level = {r["level"]: r for r in rows}
    assert by_level[0]["px"] == 16.0 and by_level[0]["rem"] == 1.0
    assert abs(by_level[4]["px"] - 39.06) < 0.01, by_level[4]
    assert abs(by_level[-1]["rem"] - 0.8) < 0.001, by_level[-1]
    assert by_level[-1]["lh"] == "1.5" and by_level[4]["lh"] == "1.15"
    out = render(rows)
    assert "--text-base: 1.000rem;" in out
    assert "0.800rem" in out
    try:
        compute(16, 0.9, -1, 2)
        raise AssertionError("ratio <= 1 should be rejected")
    except ValueError:
        pass
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", type=float, default=16)
    ap.add_argument("--ratio", type=float, default=1.25)
    ap.add_argument("--min", dest="lo", type=int, default=-1)
    ap.add_argument("--max", dest="hi", type=int, default=4)
    ap.add_argument("--prefix", default="text")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.base <= 0 or args.ratio <= 1 or args.lo > args.hi or args.hi - args.lo > 10:
        print("error: base > 0, ratio > 1, min <= max and at most 11 steps required", file=sys.stderr)
        return 2
    print(render(compute(args.base, args.ratio, args.lo, args.hi), args.prefix))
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

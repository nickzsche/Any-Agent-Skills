#!/usr/bin/env python3
"""WCAG contrast ratio for foreground/background colour pairs.

Usage:
  python3 contrast.py "#0b0b0b" "#ffffff" ["#767676" "#ffffff" ...]  (pairs of fg bg)
  python3 contrast.py --json "#000" "#fff"
  python3 contrast.py --self-test

Each pair is scored for normal text (AA >= 4.5, AAA >= 7) and large text
(>= 18pt or 14pt bold: AA >= 3, AAA >= 4.5). Also lists the component boundaries:
AA large text only, AA normal text, AAA normal text.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def parse(hexstr: str) -> tuple[float, float, float]:
    m = HEX.match(hexstr.strip())
    if not m:
        raise ValueError(f"'{hexstr}' is not a 3- or 6-digit hex colour")
    h = m.group(1)
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return v[0], v[1], v[2]


def luminance(rgb: tuple[float, float, float]) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg: str, bg: str) -> dict:
    l1, l2 = luminance(parse(fg)), luminance(parse(bg))
    if l1 < l2:
        l1, l2 = l2, l1
    ratio = (l1 + 0.05) / (l2 + 0.05)
    return {"fg": fg, "bg": bg, "ratio": round(ratio, 2),
            "aa_large": ratio >= 3, "aa_normal": ratio >= 4.5,
            "aaa_large": ratio >= 4.5, "aaa_normal": ratio >= 7}


def grade(r: dict) -> str:
    if r["aaa_normal"]:
        return "AAA"
    if r["aa_normal"]:
        return "AA"
    if r["aa_large"]:
        return "AA large only"
    return "FAIL"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("colours", nargs="*", help="fg bg pairs")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        assert contrast("#000000", "#ffffff")["ratio"] == 21.0
        assert contrast("#777", "#fff")["ratio"] == 4.48, contrast("#777", "#fff")
        r = contrast("#767676", "#ffffff")
        assert r["aa_normal"] and not r["aaa_normal"], r
        assert grade(contrast("#999", "#fff")) == "FAIL"
        assert grade(contrast("#595959", "#fff")) == "AAA"
        print("self-test ok")
        return 0

    if len(args.colours) < 2 or len(args.colours) % 2:
        ap.error("pass an even number of colours: fg bg [fg bg ...]")
    try:
        results = [contrast(args.colours[i], args.colours[i + 1])
                   for i in range(0, len(args.colours), 2)]
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, indent=2))
        return 0
    print(f"{'FG':<10}{'BG':<10}{'Ratio':>7}  Grade")
    for r in results:
        print(f"{r['fg']:<10}{r['bg']:<10}{r['ratio']:>6.2f}:1  {grade(r)}")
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

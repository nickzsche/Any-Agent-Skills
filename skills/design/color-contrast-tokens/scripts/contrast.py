#!/usr/bin/env python3
"""WCAG 2.1 contrast audit for CSS custom-property color tokens.

Usage:
  python3 contrast.py --css theme.css --list
  python3 contrast.py --css theme.css --pairs "--text:--bg,--accent:--bg" [--min 4.5]
  python3 contrast.py --self-test

Stdlib only. Alpha channels and color-mix() are reported as unresolved, never guessed.
"""
from __future__ import annotations

import argparse
import colorsys
import re
import sys
from pathlib import Path

DECL = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+);")
HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RGB = re.compile(r"^rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.%]+))?\s*\)$")
HSL = re.compile(r"^hsla?\(\s*([\d.]+)(?:deg)?[ ,]+([\d.]+)%[ ,]+([\d.]+)%")


def srgb_to_lin(channel: float) -> float:
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(rgb: tuple[float, float, float]) -> float:
    r, g, b = (srgb_to_lin(c / 255.0) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def parse_color(value: str):
    """Return (r,g,b) or ('unresolved', reason)."""
    v = value.strip()
    m = HEX.match(v)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = RGB.match(v)
    if m:
        alpha = m.group(4)
        if alpha and alpha not in ("1", "1.0", "100%"):
            return ("unresolved", f"alpha {alpha}")
        return tuple(float(m.group(i)) for i in (1, 2, 3))
    m = HSL.match(v)
    if m:
        h, s, l = (float(m.group(i)) for i in (1, 2, 3))
        r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, l / 100.0, s / 100.0)
        return (r * 255, g * 255, b * 255)
    return ("unresolved", f"cannot parse '{v}'")


def parse_tokens(css: str) -> dict[str, str]:
    return {name: val.strip() for name, val in DECL.findall(css)}


def resolve(name: str, tokens: dict[str, str], depth: int = 0):
    if depth > 4 or name not in tokens:
        return ("unresolved", f"{name} not defined")
    value = tokens[name]
    m = re.match(r"^var\(\s*(--[A-Za-z0-9_-]+)\s*\)$", value)
    if m:
        return resolve(m.group(1), tokens, depth + 1)
    if "color-mix(" in value:
        return ("unresolved", "color-mix()")
    return parse_color(value)


def level_for(ratio: float) -> str:
    if ratio >= 7:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    if ratio >= 3:
        return "AA-large"
    return "none"


def audit(tokens: dict[str, str], pairs: list[tuple[str, str]], minimum: float):
    rows = []
    for fg, bg in pairs:
        a = resolve(fg, tokens)
        b = resolve(bg, tokens)
        if isinstance(a, tuple) and a and a[0] == "unresolved":
            rows.append((fg, bg, None, "unresolved", f"SKIP ({a[1]})"))
            continue
        if isinstance(b, tuple) and b and b[0] == "unresolved":
            rows.append((fg, bg, None, "unresolved", f"SKIP ({b[1]})"))
            continue
        ratio = contrast(a, b)
        lvl = level_for(ratio)
        verdict = "PASS" if ratio >= minimum else f"FAIL (needs {minimum:.2f})"
        rows.append((fg, bg, ratio, lvl, verdict))
    return rows


def render(rows) -> str:
    width = max((len(f"{f} on {b}") for f, b, *_ in rows), default=20)
    width = max(width, 20)
    out = [f"{'PAIR':<{width}}  {'RATIO':>8}  {'LEVEL':<10} VERDICT"]
    for fg, bg, ratio, lvl, verdict in rows:
        r = f"{ratio:7.2f}:1" if ratio is not None else f"{'-':>8}"
        out.append(f"{fg + ' on ' + bg:<{width}}  {r}  {lvl:<10} {verdict}")
    return "\n".join(out)


def parse_pairs(spec: str) -> list[tuple[str, str]]:
    pairs = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise SystemExit(f"bad pair '{item}', expected --fg:--bg")
        fg, bg = item.split(":", 1)
        fg, bg = fg.strip(), bg.strip()
        fg = fg if fg.startswith("--") else "--" + fg
        bg = bg if bg.startswith("--") else "--" + bg
        pairs.append((fg, bg))
    return pairs


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--css")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--pairs", default="")
    ap.add_argument("--min", type=float, default=4.5)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.css:
        ap.error("--css is required")

    css = Path(args.css).read_text(encoding="utf-8", errors="ignore")
    tokens = parse_tokens(css)
    if not tokens:
        print("no CSS custom properties found", file=sys.stderr)
        return 2

    if args.list or not args.pairs:
        for name, value in tokens.items():
            parsed = resolve(name, tokens)
            shown = f"{value}  [{parsed[1]}]" if parsed[0] == "unresolved" else value
            print(f"{name:<24} {shown}")
        if not args.pairs:
            return 0

    rows = audit(tokens, parse_pairs(args.pairs), args.min)
    print(render(rows))
    return 1 if any(r[4].startswith("FAIL") for r in rows) else 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    white, black = (255, 255, 255), (0, 0, 0)
    assert abs(contrast(white, black) - 21.0) < 0.01
    assert abs(contrast(white, white) - 1.0) < 0.001
    grey = parse_color("#767676")
    ratio = contrast(grey, white)
    assert 4.5 <= ratio < 4.6, ratio
    assert level_for(ratio) == "AA"
    assert level_for(7.1) == "AAA"
    assert level_for(3.2) == "AA-large"
    assert level_for(1.2) == "none"

    tokens = parse_tokens(
        ":root{--bg:#fff;--text:#111;--alias:var(--text);--glass:rgba(0,0,0,0.5);"
        "--mix:color-mix(in srgb, red, blue);--sup:#3b82f6;}"
    )
    assert resolve("--alias", tokens) == resolve("--text", tokens)
    assert resolve("--glass", tokens)[0] == "unresolved"
    assert resolve("--mix", tokens)[0] == "unresolved"
    rows = audit(tokens, [("--text", "--bg"), ("--sup", "--bg"), ("--glass", "--bg")], 4.5)
    assert rows[0][2] > 16 and rows[0][4] == "PASS", rows[0]
    assert rows[1][4].startswith("FAIL"), rows[1]
    assert rows[2][4].startswith("SKIP"), rows[2]
    assert parse_color("hsl(0, 100%, 50%)")[0] > 250  # red
    print("self-test ok")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except OSError as e:
        raise SystemExit(_file_error(e))

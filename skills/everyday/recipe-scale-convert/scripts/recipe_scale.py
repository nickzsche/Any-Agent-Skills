#!/usr/bin/env python3
"""Scale a plain-text recipe's ingredient quantities by factor or serving ratio.

Usage:
  python3 recipe_scale.py recipe.txt --factor 1.5
  python3 recipe_scale.py recipe.txt --servings 6 --from 4
  python3 recipe_scale.py --self-test

Lines whose first token is a number, fraction or mixed fraction are scaled.
Other lines pass through unchanged. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from fractions import Fraction
from pathlib import Path

NUM = re.compile(
    r"^(?P<qty>\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?)\s*(?P<rest>.*)$"
)


def parse_qty(text: str) -> Fraction | None:
    text = text.strip()
    if "/" in text and " " in text:
        whole, frac = text.split(" ", 1)
        return Fraction(int(whole)) + Fraction(frac)
    if "/" in text:
        return Fraction(text)
    try:
        return Fraction(text.replace(",", "."))
    except (ValueError, ZeroDivisionError):
        return None


def format_qty(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    # show mixed number when > 1 and denominator is common, else 2 decimals
    if value.denominator <= 16:
        whole, rem = divmod(value.numerator, value.denominator)
        frac = f"{rem}/{value.denominator}"
        return f"{whole} {frac}" if whole else frac
    return f"{float(value):.2f}".rstrip("0").rstrip(".")


def scale_line(line: str, factor: Fraction) -> str:
    m = NUM.match(line)
    if not m:
        return line
    qty = parse_qty(m.group("qty"))
    if qty is None:
        return line
    return f"{format_qty(qty * factor)} {m.group('rest')}".rstrip()


def scale_recipe(text: str, factor: Fraction) -> str:
    return "\n".join(scale_line(line, factor) for line in text.splitlines()) + ("\n" if text.endswith("\n") else "")


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert parse_qty("1 1/2") == Fraction(3, 2)
    assert parse_qty("1/2") == Fraction(1, 2)
    assert parse_qty("1,5") == Fraction(3, 2)
    assert scale_line("200 g flour", Fraction(3, 2)) == "300 g flour"
    assert scale_line("1 1/2 cups milk", Fraction(2)) == "3 cups milk"
    assert scale_line("2 eggs", Fraction(1, 2)) == "1 eggs"
    assert scale_line("Salt to taste", Fraction(2)) == "Salt to taste"
    out = scale_recipe("1/2 tsp salt\n200 g flour\n", Fraction(2))
    assert out == "1 tsp salt\n400 g flour\n", repr(out)
    assert scale_line("1 1/2 cups milk", Fraction(1, 2)) == "3/4 cups milk"
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("recipe", nargs="?")
    ap.add_argument("--factor", type=float)
    ap.add_argument("--servings", type=float)
    ap.add_argument("--from", dest="original", type=float)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.recipe:
        ap.print_help()
        return 2
    if args.factor is not None:
        factor = Fraction(str(args.factor))
    elif args.servings and args.original:
        factor = Fraction(str(args.servings)) / Fraction(str(args.original))
    else:
        print("error: give --factor or both --servings and --from", file=sys.stderr)
        return 2
    text = Path(args.recipe).read_text(encoding="utf-8")
    print(scale_recipe(text, factor), end="")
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

#!/usr/bin/env python3
"""Compute the final price after stacked discounts, in the order a shop applies them.

Usage:
  python3 discount_stack.py --price 120 --discounts "10%,20%,5"
  python3 discount_stack.py --self-test

Discount grammar: "N%" for a percentage off the current price, "N" for a fixed amount off.
Percentages compound in the order given; a fixed amount never drops the price below zero.
Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from decimal import Decimal, ROUND_HALF_UP


def parse(spec: str) -> list[tuple[str, Decimal]]:
    out = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        if item.endswith("%"):
            out.append(("pct", Decimal(item[:-1])))
        else:
            out.append(("fixed", Decimal(item)))
    if not out:
        raise ValueError("no discounts given")
    for kind, v in out:
        if v < 0 or (kind == "pct" and v > 100):
            raise ValueError(f"bad discount value {v}")
    return out


def apply(price: Decimal, discounts: list[tuple[str, Decimal]]) -> list[tuple[str, Decimal, Decimal]]:
    """Return one row per discount: (label, amount_off, price_after)."""
    rows, cur = [], price
    for kind, v in discounts:
        off = (cur * v / 100).quantize(Decimal("0.01"), ROUND_HALF_UP) if kind == "pct" else min(v, cur).quantize(Decimal("0.01"))
        cur = (cur - off).quantize(Decimal("0.01"), ROUND_HALF_UP)
        label = f"{v}%" if kind == "pct" else f"{v} off"
        rows.append((label, off, cur))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--price", type=Decimal)
    ap.add_argument("--discounts", help='comma list like "10%,20%,5"')
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.price is None or not args.discounts:
        ap.error("--price and --discounts are required")
    if args.price < 0:
        print("error: --price must be >= 0", file=sys.stderr)
        return 2
    try:
        discs = parse(args.discounts)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    rows = apply(args.price, discs)
    print(f"List price: {args.price}")
    for label, off, after in rows:
        print(f"  -{off:>8}  {label:<10} -> {after}")
    total_off = sum((r[1] for r in rows), Decimal("0"))
    pct = (total_off / args.price * 100).quantize(Decimal("0.1")) if args.price else Decimal("0")
    print(f"Final: {rows[-1][2]}  (saved {total_off}, {pct}%)")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    P = Decimal
    rows = apply(P("120"), [("pct", P(10)), ("pct", P(20)), ("fixed", P(5))])
    assert [r[2] for r in rows] == [P("108.00"), P("86.40"), P("81.40")], rows
    # Order matters: fixed first then percentages beats percentages first then fixed
    a = apply(P("100"), [("fixed", P(10)), ("pct", P(20))])[-1][2]
    b = apply(P("100"), [("pct", P(20)), ("fixed", P(10))])[-1][2]
    assert a == P("72.00") and b == P("70.00"), (a, b)
    # Fixed amount cannot go below zero
    assert apply(P("3"), [("fixed", P(10))])[-1][2] == P("0.00")
    # 100% empties the basket
    assert apply(P("50"), [("pct", P(100))])[-1][2] == P("0.00")
    for bad in ("", "abc", "-5%", "110%", "5%%"):
        try:
            parse(bad)
        except Exception:
            pass
        else:
            raise AssertionError(f"expected error for {bad!r}")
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

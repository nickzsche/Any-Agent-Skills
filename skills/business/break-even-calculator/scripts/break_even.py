#!/usr/bin/env python3
"""Compute break-even point, margin of safety and profit at an expected volume.

Usage:
  python3 break_even.py --fixed 50000 --price 120 --variable 45 [--expected 900] [--currency TRY]
  python3 break_even.py --self-test

Exit 0 on success, 2 on invalid inputs (price <= variable cost, negative fixed costs).
"""
from __future__ import annotations

import argparse
import math
import sys


def compute(fixed: float, price: float, variable: float, expected: float | None = None) -> dict:
    if fixed < 0 or price <= 0 or variable < 0:
        raise ValueError("fixed >= 0, price > 0, variable >= 0 required")
    contribution = price - variable
    if contribution <= 0:
        raise ValueError("price must exceed variable cost per unit")
    be_units_exact = fixed / contribution
    be_units = math.ceil(be_units_exact)
    be_revenue = be_units_exact * price
    result = {
        "contribution": contribution,
        "margin_ratio": contribution / price,
        "be_units_exact": be_units_exact,
        "be_units": be_units,
        "be_revenue": be_revenue,
    }
    if expected is not None:
        result["expected"] = expected
        result["profit"] = expected * contribution - fixed
        result["margin_of_safety"] = (expected - be_units_exact) / expected if expected > 0 else 0.0
    return result


def money(x: float) -> str:
    return f"{x:,.2f}"


def render(res: dict, currency: str) -> str:
    lines = [
        f"Contribution margin per unit: {money(res['contribution'])} {currency}",
        f"Contribution margin ratio:    {res['margin_ratio'] * 100:.1f}%",
        f"Break-even units:             {res['be_units_exact']:.2f} (sell {res['be_units']} whole units)",
        f"Break-even revenue:           {money(res['be_revenue'])} {currency}",
    ]
    if "expected" in res:
        lines.append(
            f"At {res['expected']:g} units: profit {money(res['profit'])} {currency}, "
            f"margin of safety {res['margin_of_safety'] * 100:.1f}%"
        )
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = compute(50000, 120, 45, 900)
    assert res["contribution"] == 75
    assert abs(res["margin_ratio"] - 0.625) < 1e-9
    assert res["be_units_exact"] == 666.6666666666666
    assert res["be_units"] == 667
    assert abs(res["profit"] - 17500) < 1e-9
    assert abs(res["margin_of_safety"] - (900 - 50000 / 75) / 900) < 1e-9
    loss = compute(50000, 120, 45, 500)
    assert loss["profit"] < 0
    try:
        compute(1000, 50, 50)
        raise AssertionError("zero contribution should raise")
    except ValueError:
        pass
    try:
        compute(-1, 50, 10)
        raise AssertionError("negative fixed should raise")
    except ValueError:
        pass
    assert "Break-even units" in render(res, "TRY")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixed", type=float)
    ap.add_argument("--price", type=float)
    ap.add_argument("--variable", type=float)
    ap.add_argument("--expected", type=float)
    ap.add_argument("--currency", default="TRY")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.fixed is None or args.price is None or args.variable is None:
        ap.print_help()
        return 2
    try:
        res = compute(args.fixed, args.price, args.variable, args.expected)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res, args.currency))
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

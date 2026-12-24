#!/usr/bin/env python3
"""Customer lifetime value from average order value, purchase frequency, margin and churn.

Usage:
  python3 clv_calc.py --aov 60 --orders-per-year 4 --margin 0.3 --churn 0.25
  python3 clv_calc.py --aov 60 --orders-per-year 4 --margin 0.3 --churn 0.25 --discount 0.1
  python3 clv_calc.py --self-test

Simple CLV = AOV * orders/year * margin / churn (annual churn as a fraction). With a discount
rate, CLV = annual contribution * (1 + d) / (churn + d) approximated as a geometric series.
Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys


def clv(aov: float, orders: float, margin: float, churn: float, discount: float = 0.0, cac: float | None = None) -> dict:
    if aov <= 0 or orders <= 0 or margin <= 0 or churn <= 0 or churn > 1 or discount < 0 or discount > 1:
        raise ValueError("need positive aov/orders/margin, 0 < churn <= 1, 0 <= discount <= 1")
    annual = aov * orders * margin
    years = 1 / churn if discount == 0 else (1 + discount) / (churn + discount)
    value = annual * years
    out = {"annual": annual, "years": years, "clv": value}
    if cac is not None:
        if cac < 0:
            raise ValueError("cac must be >= 0")
        out["ratio"] = value / cac if cac else float("inf")
        out["payback_days"] = 365 * cac / annual if annual else float("inf")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aov", type=float, help="average order value")
    ap.add_argument("--orders-per-year", type=float, help="orders per customer per year")
    ap.add_argument("--margin", type=float, help="gross margin as a fraction, e.g. 0.3")
    ap.add_argument("--churn", type=float, help="annual churn rate as a fraction, e.g. 0.25")
    ap.add_argument("--discount", type=float, default=0.0, help="annual discount rate, optional")
    ap.add_argument("--cac", type=float, default=None, help="customer acquisition cost, optional")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if None in (args.aov, args.orders_per_year, args.margin, args.churn):
        ap.error("--aov, --orders-per-year, --margin and --churn are required")
    try:
        r = clv(args.aov, args.orders_per_year, args.margin, args.churn, args.discount, args.cac)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"Annual contribution per customer: {r['annual']:.2f}")
    print(f"Expected customer lifetime: {r['years']:.2f} years")
    print(f"CLV: {r['clv']:.2f}")
    if "ratio" in r:
        print(f"CAC: {args.cac:.2f}  CLV:CAC = {r['ratio']:.1f}  payback {r['payback_days']:.0f} days")
        if r["ratio"] < 3:
            print("WARNING: CLV:CAC below 3; acquisition spend is too high or churn too high")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = clv(60, 4, 0.3, 0.25)
    assert abs(r["annual"] - 72) < 1e-9 and abs(r["years"] - 4) < 1e-9 and abs(r["clv"] - 288) < 1e-9, r
    r = clv(60, 4, 0.3, 0.25, discount=0.1)
    assert abs(r["years"] - (1.1 / 0.35)) < 1e-9 and r["clv"] < 288, r
    r = clv(60, 4, 0.3, 0.25, cac=72)
    assert abs(r["ratio"] - 4) < 1e-9 and abs(r["payback_days"] - 365) < 1e-9, r
    for bad in ((0, 4, 0.3, 0.25), (60, 0, 0.3, 0.25), (60, 4, 0, 0.25), (60, 4, 0.3, 0), (60, 4, 0.3, 1.5), (60, 4, 0.3, 0.25, 1.5)):
        try:
            clv(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        clv(60, 4, 0.3, 0.25, cac=-1)
    except ValueError:
        pass
    else:
        raise AssertionError("negative CAC accepted")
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

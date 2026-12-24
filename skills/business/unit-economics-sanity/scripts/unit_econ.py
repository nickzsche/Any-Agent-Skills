#!/usr/bin/env python3
"""LTV, CAC payback and LTV:CAC from first principles.

Usage:
  python3 unit_econ.py --arpu 100 --margin 0.8 --churn 0.05 --cac 1200
                       [--min-payback 12] [--min-ratio 3.0]
  python3 unit_econ.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys


def compute(arpu: float, margin: float, churn: float, cac: float) -> dict:
    if not 0 < margin <= 1:
        raise ValueError("margin must be a fraction in (0, 1]")
    if not 0 < churn < 1:
        raise ValueError("churn must be a fraction in (0, 1)")
    gross_profit = arpu * margin
    ltv = gross_profit / churn
    payback = cac / gross_profit if gross_profit else float("inf")
    ratio = ltv / cac if cac else float("inf")
    return {
        "arpu": arpu, "margin": margin, "churn": churn, "cac": cac,
        "gross_profit": gross_profit, "implied_lifetime_months": 1 / churn,
        "ltv": ltv, "payback_months": payback, "ltv_cac": ratio,
        "warnings": [],
    }


def annotate(res: dict) -> None:
    w = res["warnings"]
    if res["churn"] < 0.01:
        w.append("churn under 1%/month: LTV is extremely sensitive here, verify with a cohort")
    if res["churn"] < 0.009:
        w.append("churn looks annual, ARPU looks monthly: convert to a monthly equivalent")
    if res["ltv_cac"] > 50:
        w.append("LTV:CAC above 50x is almost always a units error, not a great business")
    if res["cac"] <= 0:
        w.append("CAC <= 0: did you leave out sales cost?")


def render(res: dict, min_payback: float, min_ratio: float) -> tuple[str, bool]:
    ok_payback = res["payback_months"] <= min_payback
    ok_ratio = res["ltv_cac"] >= min_ratio
    lines = [
        f"ARPU          {res['arpu']:>10.2f} /month",
        f"gross margin  {res['margin'] * 100:>10.1f}%",
        f"churn         {res['churn'] * 100:>10.1f}% /month  "
        f"(implied lifetime {res['implied_lifetime_months']:.1f} months)",
        f"CAC           {res['cac']:>10.2f}",
        "",
        f"gross profit/mo {res['gross_profit']:>8.2f}",
        f"LTV            {res['ltv']:>9.2f}  -> LTV:CAC {res['ltv_cac']:.2f}x  "
        f"{'PASS' if ok_ratio else 'FAIL'} (min {min_ratio:.2f})",
        f"payback        {res['payback_months']:>9.1f} months  "
        f"{'PASS' if ok_payback else 'FAIL'} (max {min_payback:g})",
    ]
    passed = ok_payback and ok_ratio
    lines.append("verdict: " + ("unit economics clear the stated thresholds"
                                if passed else "unit economics do not clear the stated thresholds"))
    for w in res["warnings"]:
        lines.append(f"warning: {w}")
    return "\n".join(lines), passed


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arpu", type=float)
    ap.add_argument("--price", type=float)
    ap.add_argument("--margin", type=float, default=0.8)
    ap.add_argument("--churn", type=float)
    ap.add_argument("--cac", type=float)
    ap.add_argument("--min-payback", type=float, default=12.0)
    ap.add_argument("--min-ratio", type=float, default=3.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    arpu = args.arpu if args.arpu is not None else args.price
    if arpu is None or args.churn is None or args.cac is None:
        ap.error("need --arpu (or --price), --churn and --cac")
    try:
        res = compute(arpu, args.margin, args.churn, args.cac)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    annotate(res)
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    text, passed = render(res, args.min_payback, args.min_ratio)
    print(text)
    return 0 if passed else 1


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = compute(100, 0.8, 0.05, 1200)
    annotate(res)
    assert abs(res["ltv"] - 1600) < 1e-9, res
    assert abs(res["payback_months"] - 15.0) < 1e-9
    assert abs(res["ltv_cac"] - 1600 / 1200) < 1e-9
    assert not res["warnings"]

    text, passed = render(res, 12, 3.0)
    assert passed is False
    assert "FAIL (max 12)" in text

    good = compute(160, 0.8, 0.05, 600)
    annotate(good)
    _, passed_good = render(good, 12, 3.0)
    assert passed_good is True, good

    tiny = compute(100, 0.8, 0.005, 500)
    annotate(tiny)
    assert any("verify with a cohort" in w for w in tiny["warnings"]), tiny["warnings"]
    assert any("annual" in w for w in tiny["warnings"])

    try:
        compute(100, 1.5, 0.05, 100)
    except ValueError:
        pass
    else:
        raise AssertionError("margin > 1 should be rejected")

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

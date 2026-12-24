#!/usr/bin/env python3
"""Freelance quote: hours x rate, plus expenses, plus margin, plus tax."""
import argparse
import json


def quote(hours, rate, expenses=0.0, margin_pct=0.0, tax_pct=0.0, discount_pct=0.0):
    if min(hours, rate) < 0 or min(expenses, margin_pct, tax_pct, discount_pct) < 0:
        raise ValueError("no negative inputs")
    if discount_pct >= 100:
        raise ValueError("discount must be below 100 %")
    labour = hours * rate
    pre_margin = labour + expenses
    margin = pre_margin * margin_pct / 100
    subtotal = pre_margin + margin
    discount = subtotal * discount_pct / 100
    taxed_base = subtotal - discount
    tax = taxed_base * tax_pct / 100
    total = taxed_base + tax
    return {"labour": labour, "expenses": expenses, "margin": margin, "subtotal": subtotal,
            "discount": discount, "tax": tax, "total": total,
            "effective_rate": taxed_base / hours if hours else None}


def report(q, h, r, e, m, t, d):
    print(f"hours x rate      {h:g} x {r:,.2f} = {q['labour']:,.2f}")
    if e:
        print(f"expenses          {q['expenses']:,.2f}")
    if m:
        print(f"margin {m:g} %       {q['margin']:,.2f}")
    print(f"subtotal          {q['subtotal']:,.2f}")
    if d:
        print(f"discount {d:g} %     {q['discount']:,.2f}")
    if t:
        print(f"tax {t:g} %           {q['tax']:,.2f}")
    print(f"total             {q['total']:,.2f}")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    q = quote(10, 100)
    assert abs(q["total"] - 1000) < 1e-9 and q["effective_rate"] == 100, q
    q = quote(10, 100, expenses=250, margin_pct=15, tax_pct=20, discount_pct=10)
    # labour 1000 + 250 = 1250; +15% = 1437.5; -10% = 1293.75; +20% tax = 1552.5
    assert abs(q["subtotal"] - 1437.5) < 1e-9, q
    assert abs(q["total"] - 1552.5) < 1e-9, q
    assert abs(q["effective_rate"] - 129.375) < 1e-9, q
    assert quote(0, 100)["effective_rate"] is None
    try:
        quote(10, 100, discount_pct=100)
    except ValueError:
        pass
    else:
        raise AssertionError("100% discount not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--hours", type=float)
    ap.add_argument("--rate", type=float)
    ap.add_argument("--expenses", type=float, default=0.0)
    ap.add_argument("--margin-pct", type=float, default=0.0)
    ap.add_argument("--tax-pct", type=float, default=0.0)
    ap.add_argument("--discount-pct", type=float, default=0.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.hours is None or a.rate is None:
        ap.error("--hours and --rate are required")
    q = quote(a.hours, a.rate, a.expenses, a.margin_pct, a.tax_pct, a.discount_pct)
    if a.json:
        print(json.dumps(q, indent=2))
    else:
        report(q, a.hours, a.rate, a.expenses, a.margin_pct, a.tax_pct, a.discount_pct)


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

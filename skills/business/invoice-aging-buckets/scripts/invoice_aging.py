#!/usr/bin/env python3
"""Bucket outstanding invoices by days past due and rank debtors.

Usage:
  python3 invoice_aging.py invoices.csv --as-of 2026-03-31 [--top 5]
  python3 invoice_aging.py --self-test

CSV columns: invoice_no, customer, due_date, amount, paid_amount (optional).
Exit 0 on success, 2 on bad input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import date

BUCKETS = ["current", "1-30", "31-60", "61-90", "90+"]


def bucket_for(days: int) -> str:
    if days <= 0:
        return "current"
    if days <= 30:
        return "1-30"
    if days <= 60:
        return "31-60"
    if days <= 90:
        return "61-90"
    return "90+"


def parse_date(s: str) -> date:
    return date.fromisoformat(s.strip())


def analyze(rows: list[dict[str, str]], as_of: date) -> dict:
    buckets = {b: {"count": 0, "amount": 0.0, "oldest_days": None} for b in BUCKETS}
    debtors: dict[str, float] = defaultdict(float)
    total = 0.0
    for i, r in enumerate(rows, 2):
        try:
            due = parse_date(r["due_date"])
            amount = float(r["amount"])
            paid = float(r.get("paid_amount") or 0)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"row {i}: {exc}") from exc
        outstanding = round(amount - paid, 2)
        if outstanding <= 0:
            continue
        days = (as_of - due).days
        b = bucket_for(days)
        buckets[b]["count"] += 1
        buckets[b]["amount"] = round(buckets[b]["amount"] + outstanding, 2)
        if buckets[b]["oldest_days"] is None or days > buckets[b]["oldest_days"]:
            buckets[b]["oldest_days"] = days
        debtors[r.get("customer", "?")] += outstanding
        total += outstanding
    ranked = sorted(debtors.items(), key=lambda kv: (-kv[1], kv[0]))
    for v in buckets.values():
        if v["oldest_days"] is None:
            v["oldest_days"] = 0
    return {
        "as_of": as_of, "buckets": buckets, "total": round(total, 2),
        "debtors": [(c, round(a, 2)) for c, a in ranked],
        "overdue_total": round(sum(v["amount"] for k, v in buckets.items() if k != "current"), 2),
    }


def render(res: dict, top: int = 5) -> str:
    lines = [f"Receivables aging as of {res['as_of'].isoformat()}"]
    for b in BUCKETS:
        v = res["buckets"][b]
        oldest = f"oldest {v['oldest_days']}d" if v["count"] else "-"
        lines.append(f"{b:>8}  count={v['count']:<3} outstanding={v['amount']:>12,.2f}  {oldest}")
    lines.append(f"Total outstanding: {res['total']:,.2f}  (overdue: {res['overdue_total']:,.2f})")
    if res["debtors"]:
        lines.append("Top debtors: " + ", ".join(f"{c} {a:,.2f}" for c, a in res["debtors"][:top]))
    else:
        lines.append("Top debtors: none")
    return "\n".join(lines)


SAMPLE_ROWS = [
    {"invoice_no": "INV-1", "customer": "Aster", "due_date": "2026-04-10", "amount": "1200", "paid_amount": "0"},
    {"invoice_no": "INV-2", "customer": "Bora", "due_date": "2026-03-20", "amount": "800", "paid_amount": "300"},
    {"invoice_no": "INV-3", "customer": "Aster", "due_date": "2026-02-15", "amount": "2400", "paid_amount": "0"},
    {"invoice_no": "INV-4", "customer": "Cem", "due_date": "2025-12-01", "amount": "500", "paid_amount": "500"},
    {"invoice_no": "INV-5", "customer": "Dora", "due_date": "2025-11-15", "amount": "300", "paid_amount": "0"},
]


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = analyze(SAMPLE_ROWS, date(2026, 3, 31))
    b = res["buckets"]
    assert b["current"] == {"count": 1, "amount": 1200.0, "oldest_days": -10}
    assert b["1-30"] == {"count": 1, "amount": 500.0, "oldest_days": 11}
    assert b["31-60"] == {"count": 1, "amount": 2400.0, "oldest_days": 44}
    assert b["61-90"] == {"count": 0, "amount": 0.0, "oldest_days": 0}
    assert b["90+"] == {"count": 1, "amount": 300.0, "oldest_days": 136}
    assert res["total"] == 4400.0 and res["overdue_total"] == 3200.0
    assert res["debtors"][0] == ("Aster", 3600.0)
    assert bucket_for(0) == "current" and bucket_for(1) == "1-30" and bucket_for(90) == "61-90" and bucket_for(91) == "90+"
    out = render(res, top=2)
    assert "Total outstanding: 4,400.00" in out and "Top debtors: Aster 3,600.00, Bora 500.00" in out
    assert render(analyze([], date(2026, 1, 1))) .endswith("none")
    try:
        analyze([{"due_date": "nope", "amount": "1"}], date(2026, 1, 1))
        raise AssertionError("bad date should raise")
    except ValueError:
        pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--as-of", help="YYYY-MM-DD report date (default today)")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("csv path required (or --self-test)")
    try:
        as_of = parse_date(args.as_of) if args.as_of else date.today()
        with open(args.path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        res = analyze(rows, as_of)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res, args.top))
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

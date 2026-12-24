#!/usr/bin/env python3
"""Prorate a subscription refund or mid-cycle upgrade charge by actual days.

Usage:
  python3 proration.py --price 30 --cycle-start 2026-01-01 --cycle-end 2026-01-31 \
      --change-date 2026-01-11 [--mode refund|charge] [--new-price 40] [--json]
  python3 proration.py --self-test
"""
from __future__ import annotations

import argparse
import datetime as dt
import json


def days(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def prorate(price: float, start: str, end: str, change: str, mode: str, new_price: float | None) -> dict:
    total = days(start, end)
    used = days(start, change)
    remaining = days(change, end)
    if total <= 0:
        raise ValueError("cycle-end must be after cycle-start")
    if used < 0 or remaining < 0 or used > total:
        raise ValueError("change-date must fall inside the cycle")
    daily = price / total
    if mode == "refund":
        amount = daily * remaining
        lines = [("unused days refunded", remaining, amount)]
        kind = "refund"
    else:
        target = new_price if new_price is not None else price
        remaining_value_old = daily * remaining
        remaining_value_new = (target / total) * remaining
        amount = remaining_value_new - remaining_value_old
        lines = [("remaining value at old price", remaining, remaining_value_old),
                 ("remaining value at new price", remaining, remaining_value_new)]
        kind = "charge" if amount >= 0 else "credit"
    return {
        "cycle_days": total,
        "used_days": used,
        "remaining_days": remaining,
        "daily_rate": round(daily, 4),
        "mode": mode,
        "kind": kind,
        "amount": round(amount, 2),
        "lines": [{"label": l, "days": d, "amount": round(v, 2)} for l, d, v in lines],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--price", type=float)
    ap.add_argument("--cycle-start")
    ap.add_argument("--cycle-end")
    ap.add_argument("--change-date")
    ap.add_argument("--mode", choices=["refund", "charge"], default="refund")
    ap.add_argument("--new-price", type=float)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = prorate(30, "2026-01-01", "2026-01-31", "2026-01-11", "refund", None)
        assert r["cycle_days"] == 30 and r["used_days"] == 10 and r["remaining_days"] == 20, r
        assert r["amount"] == 20.0, r
        c = prorate(30, "2026-01-01", "2026-01-31", "2026-01-11", "charge", 60)
        assert c["kind"] == "charge" and c["amount"] == 20.0, c
        d = prorate(30, "2026-01-01", "2026-01-31", "2026-01-25", "charge", 15)
        assert d["kind"] == "credit" and d["amount"] == -3.0, d
        assert prorate(31, "2026-03-01", "2026-04-01", "2026-03-01", "refund", None)["amount"] == 31.0
        try:
            prorate(10, "2026-01-01", "2026-01-31", "2026-02-05", "refund", None)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    missing = [k for k in ("price", "cycle_start", "cycle_end", "change_date") if getattr(a, k) is None]
    if missing:
        ap.error("missing required args: " + ", ".join(missing))
    res = prorate(a.price, a.cycle_start, a.cycle_end, a.change_date, a.mode, a.new_price)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print("Proration")
        print(f"cycle            {a.cycle_start} .. {a.cycle_end} ({res['cycle_days']} days)")
        print(f"used             {res['used_days']} days")
        print(f"remaining        {res['remaining_days']} days")
        print(f"daily rate       {res['daily_rate']:.4f}")
        for line in res["lines"]:
            print(f"{line['label']:<34} {line['days']:>3}d  {line['amount']:>10.2f}")
        print(f"{res['kind']:<34} {'':>4}  {res['amount']:>10.2f}")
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

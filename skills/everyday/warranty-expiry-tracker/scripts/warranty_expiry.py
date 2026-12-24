#!/usr/bin/env python3
"""Track purchase warranties and list those expiring within N days of a date.

Usage:
  python3 warranty_expiry.py purchases.csv [--within 60] [--today YYYY-MM-DD]
  python3 warranty_expiry.py --self-test

CSV columns: item,purchased,months[,cost]   (purchased YYYY-MM-DD, months > 0)
Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import sys
from datetime import date, datetime, timedelta
from pathlib import Path


def parse_date(text: str) -> date:
    return datetime.strptime(text.strip(), "%Y-%m-%d").date()


def add_months(d: date, months: int) -> date:
    total = d.year * 12 + (d.month - 1) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def load_purchases(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = {c.strip().lower() for c in (reader.fieldnames or [])}
        if not {"item", "purchased", "months"} <= fields:
            raise ValueError("CSV needs columns: item,purchased,months[,cost]")
        for lineno, row in enumerate(reader, 2):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            name = row.get("item", "")
            try:
                purchased = parse_date(row["purchased"])
                months = int(row["months"])
            except ValueError as exc:
                raise ValueError(f"line {lineno}: purchased YYYY-MM-DD and integer months required") from exc
            if not name or months <= 0:
                raise ValueError(f"line {lineno}: item required and months > 0")
            cost = None
            if row.get("cost"):
                try:
                    cost = float(row["cost"])
                except ValueError as exc:
                    raise ValueError(f"line {lineno}: cost must be a number") from exc
            rows.append({"item": name, "purchased": purchased, "months": months,
                         "expiry": add_months(purchased, months), "cost": cost})
    if not rows:
        raise ValueError("no rows found")
    return rows


def upcoming(rows: list[dict], today: date, within_days: int) -> list[dict]:
    cutoff = today + timedelta(days=within_days)
    out = []
    for r in rows:
        days_left = (r["expiry"] - today).days
        if r["expiry"] <= cutoff:
            out.append({**r, "days_left": days_left})
    out.sort(key=lambda r: (r["expiry"], r["item"]))
    return out


def render(rows: list[dict], today: date, within_days: int) -> str:
    if not rows:
        return f"no warranties expiring within {within_days} days of {today.isoformat()}"
    lines = [f"Warranties expiring by {(today + timedelta(days=within_days)).isoformat()} (today {today.isoformat()}):"]
    for r in rows:
        if r["days_left"] < 0:
            status = f"expired {abs(r['days_left'])} days ago"
        elif r["days_left"] == 0:
            status = "expires today"
        else:
            status = f"{r['days_left']} days left"
        cost = f"  cost {r['cost']:.2f}" if r["cost"] is not None else ""
        lines.append(f"  {r['expiry'].isoformat()}  {r['item']}  ({status}){cost}")
    lines.append(f"{len(rows)} warranties in window")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)
    assert add_months(date(2027, 12, 31), 14) == date(2029, 2, 28)
    rows = [
        {"item": "laptop", "purchased": date(2026, 6, 1), "months": 24, "cost": 1200.0},
        {"item": "kettle", "purchased": date(2026, 1, 1), "months": 12, "cost": 40.0},
        {"item": "phone", "purchased": date(2026, 12, 1), "months": 12, "cost": 800.0},
    ]
    for r in rows:
        r["expiry"] = add_months(r["purchased"], r["months"])
    today = date(2027, 1, 1)
    win = upcoming(rows, today, 60)
    names = [r["item"] for r in win]
    assert names == ["kettle"], names
    assert win[0]["days_left"] == 0  # kettle expires 2027-01-01
    wide = upcoming(rows, today, 600)
    assert [r["item"] for r in wide] == ["kettle", "phone", "laptop"], wide
    assert wide[2]["days_left"] == (date(2028, 6, 1) - today).days
    assert "expires today" in render(win, today, 60)
    assert "expired" in render(upcoming(rows, date(2027, 3, 1), 60), date(2027, 3, 1), 60)
    assert "no warranties" in render([], today, 30)
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--within", type=int, default=60)
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.csv:
        ap.print_help()
        return 2
    try:
        rows = load_purchases(Path(args.csv))
        today = parse_date(args.today)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(upcoming(rows, today, args.within), today, args.within))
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

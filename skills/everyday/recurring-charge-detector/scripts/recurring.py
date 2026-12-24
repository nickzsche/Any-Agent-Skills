#!/usr/bin/env python3
"""Find recurring charges in a bank/card statement CSV.

Usage:
  python3 recurring.py statement.csv [--date-col D] [--desc-col S] [--amount-col A]
                                     [--currency TRY] [--min-amount 0] [--json]
  python3 recurring.py --self-test

Stdlib only. Read-only: never changes the input file.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import statistics
import sys
from datetime import date, datetime
from pathlib import Path

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y", "%Y/%m/%d")
COL_ALIASES = {
    "date": {"date", "tarih", "transaction date", "datum", "value date", "işlem tarihi"},
    "desc": {"description", "merchant", "açıklama", "aciklama", "name", "payee", "detail",
             "details", "memo", "narration"},
    "amount": {"amount", "tutar", "value", "sum", "tutar (try)", "amount (try)"},
}
PERIODS = [
    ("weekly", 5, 9),
    ("biweekly", 12, 18),
    ("monthly", 26, 35),
    ("quarterly", 80, 100),
    ("yearly", 350, 380),
]
MONTHLY_FACTOR = {"weekly": 52 / 12, "biweekly": 26 / 12, "monthly": 1.0,
                  "quarterly": 1 / 3, "yearly": 1 / 12}
NOISE = re.compile(r"\b(ltd|inc|llc|gmbh|com|net|ab|as|sa|a s|tr|turkey|istanbul)\b")


def parse_amount(text: str) -> float | None:
    s = text.strip().replace("\u00a0", "")
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")") or "-" in s[:1]
    s = re.sub(r"[^\d.,-]", "", s).replace("-", "")
    if "," in s and "." in s:
        # the last separator is the decimal point (1.234,56 vs 1,234.56)
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        value = float(s)
    except ValueError:
        return None
    return -value if neg else value


def parse_date(text: str) -> date | None:
    s = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def pick_columns(fields: list[str], forced: dict[str, str | None]) -> dict[str, str]:
    lowered = {f.strip().lower(): f for f in fields}
    out: dict[str, str] = {}
    for role, aliases in COL_ALIASES.items():
        if forced.get(role):
            out[role] = forced[role]
            continue
        match = next((lowered[a] for a in aliases if a in lowered), None)
        if match is None:
            match = next((orig for low, orig in lowered.items()
                          if any(a in low for a in aliases)), None)
        if match is None:
            raise ValueError(f"cannot find a {role} column in {fields}")
        out[role] = match
    return out


def normalise_merchant(desc: str) -> str:
    text = re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü ]+", " ", desc).upper()
    text = re.sub(r"\s+", " ", text).strip()
    text = NOISE.sub("", text.lower()).strip()
    tokens = [t for t in text.split() if len(t) > 1]
    return " ".join(tokens[:2]).upper() or "UNKNOWN"


def detect_cycle(dates: list[date]) -> tuple[str, float | None]:
    if len(dates) < 2:
        return "-", None
    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    median = statistics.median(gaps)
    for name, lo, hi in PERIODS:
        if lo <= median <= hi:
            return name, median
    return "IRREGULAR", median


def analyse(rows: list[dict], min_amount: float = 0.0):
    # Statement exports are either all-negative (outflows) or all-positive. Detect the
    # convention once from the file instead of guessing per row.
    known = [r["amount"] for r in rows if r["amount"] is not None]
    negative_share = (sum(1 for a in known if a < 0) / len(known)) if known else 0.0
    outflow_is_negative = negative_share >= 0.7

    groups: dict[str, list[tuple[date, float]]] = {}
    for r in rows:
        if r["date"] is None or r["amount"] is None:
            continue
        expense = -r["amount"] if (outflow_is_negative and r["amount"] < 0) else (
            r["amount"] if (not outflow_is_negative and r["amount"] > 0) else None)
        if expense is None or expense < min_amount:
            continue
        groups.setdefault(normalise_merchant(r["desc"]), []).append((r["date"], expense))

    newest = max((d for items in groups.values() for d, _ in items), default=None)
    found = []
    for merchant, items in groups.items():
        items.sort()
        dates = [d for d, _ in items]
        amounts = [a for _, a in items]
        cycle, median_gap = detect_cycle(dates)
        flags: list[str] = []
        if cycle == "IRREGULAR" and len(items) >= 3:
            flags.append("IRREGULAR")
        if cycle in MONTHLY_FACTOR:
            if len(amounts) >= 2 and abs(amounts[-1] - amounts[-2]) > 0.01:
                delta = amounts[-1] - amounts[-2]
                arrow = "↑" if delta > 0 else "↓"
                flags.append(f"PRICE{arrow} {delta:+.2f}")
            for (d1, a1), (d2, a2) in zip(items, items[1:]):
                if (d2 - d1).days <= 4 and abs(a2 - a1) < 0.01:
                    flags.append("DUP")
                    break
            if newest and (newest - dates[-1]).days > 60:
                flags.append(f"STALE last {dates[-1].isoformat()}")
        monthly = amounts[-1] * MONTHLY_FACTOR[cycle] if cycle in MONTHLY_FACTOR else None
        found.append({
            "merchant": merchant,
            "amount": amounts[-1],
            "cycle": cycle,
            "median_gap": median_gap,
            "count": len(items),
            "last": dates[-1].isoformat(),
            "monthly": round(monthly, 2) if monthly else None,
            "flags": sorted(set(flags)),
            "recurring": cycle in MONTHLY_FACTOR,
        })
    found.sort(key=lambda r: (not r["recurring"], -(r["monthly"] or 0), -r["amount"]))
    total = round(sum(r["monthly"] or 0 for r in found if r["recurring"]), 2)
    return found, total


def render(found, total, currency: str) -> str:
    width = max([len("merchant")] + [len(r["merchant"]) for r in found] + [20])
    lines = [f"{'merchant':<{width}}  {'amount':>10}  {'cycle':<10} {'n':>2}  {'last':<10}  "
             f"{'monthly':>9}  flags"]
    for r in found:
        monthly = f"{r['monthly']:.2f}" if r["monthly"] else "-"
        lines.append(
            f"{r['merchant']:<{width}}  {r['amount']:>10.2f}  {r['cycle']:<10} {r['count']:>2}  "
            f"{r['last']:<10}  {monthly:>9}  {' '.join(r['flags'])}".rstrip()
        )
    lines.append("-" * 60)
    rec = sum(1 for r in found if r["recurring"])
    lines.append(f"detected: {rec} recurring, est. monthly total {total:.2f} {currency}".strip())
    return "\n".join(lines)


def read_rows(text: str, forced: dict[str, str | None]) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("empty CSV")
    cols = pick_columns(reader.fieldnames, forced)
    rows = []
    for raw in reader:
        rows.append({
            "date": parse_date(raw.get(cols["date"]) or ""),
            "desc": (raw.get(cols["desc"]) or "").strip(),
            "amount": parse_amount(raw.get(cols["amount"]) or ""),
        })
    return rows


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--date-col")
    ap.add_argument("--desc-col")
    ap.add_argument("--amount-col")
    ap.add_argument("--currency", default="")
    ap.add_argument("--min-amount", type=float, default=0.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.csv:
        ap.error("give a CSV path")

    try:
        rows = read_rows(Path(args.csv).read_text(encoding="utf-8-sig", errors="replace"),
                         {"date": args.date_col, "desc": args.desc_col,
                          "amount": args.amount_col})
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    bad = sum(1 for r in rows if r["date"] is None or r["amount"] is None)
    if bad:
        print(f"warning: skipped {bad} row(s) with unparseable date/amount", file=sys.stderr)
    found, total = analyse(rows, args.min_amount)

    if args.json:
        print(json.dumps({"recurring_total_monthly": total, "items": found}, indent=2))
    else:
        print(render(found, total, args.currency))
    return 0


SAMPLE = """date,description,amount
2025-06-18,NETFLIX.COM 8661234,-149.99
2025-07-18,NETFLIX.COM 8661234,-149.99
2025-08-18,NETFLIX.COM 8661234,-149.99
2025-09-18,NETFLIX.COM 8661234,-149.99
2025-10-18,NETFLIX.COM 8661234,-149.99
2025-11-18,NETFLIX.COM 8661234,-149.99
2025-06-05,SPOTIFY AB,-49.99
2025-07-05,SPOTIFY AB,-49.99
2025-08-05,SPOTIFY AB,-49.99
2025-09-05,SPOTIFY AB,-49.99
2025-11-05,SPOTIFY AB,-59.99
2025-06-01,GYM MEMBERSHIP LTD,-450.00
2025-07-01,GYM MEMBERSHIP LTD,-450.00
2025-11-22,RANDOM SHOP 9911,-89.90
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = read_rows(SAMPLE, {"date": None, "desc": None, "amount": None})
    found, total = analyse(rows)
    by_name = {r["merchant"]: r for r in found}

    netflix = by_name["NETFLIX"]
    assert netflix["cycle"] == "monthly" and netflix["count"] == 6, netflix
    assert netflix["monthly"] == 149.99, netflix
    assert netflix["recurring"] and not netflix["flags"], netflix

    spotify = by_name["SPOTIFY"]
    assert spotify["cycle"] == "monthly", spotify
    assert any(f.startswith("PRICE↑") for f in spotify["flags"]), spotify["flags"]
    assert spotify["monthly"] == 59.99

    gym = by_name["GYM MEMBERSHIP"]
    assert any(f.startswith("STALE") for f in gym["flags"]), gym["flags"]

    assert by_name["RANDOM SHOP"]["recurring"] is False
    assert by_name["RANDOM SHOP"]["cycle"] == "-"

    assert abs(total - (149.99 + 59.99 + 450.00)) < 0.01, total

    # duplicate charge detection
    dup_rows = read_rows(
        "date,description,amount\n2025-01-10,CLOUD HOST,12.00\n2025-01-11,CLOUD HOST,12.00\n"
        "2025-02-10,CLOUD HOST,12.00\n", {"date": None, "desc": None, "amount": None})
    dup_found, _ = analyse(dup_rows)
    assert "DUP" in dup_found[0]["flags"], dup_found[0]

    # Turkish headers + comma decimals
    tr = read_rows("tarih,açıklama,tutar\n2025-01-05,SPOTIFY AB,\"59,99\"\n2025-02-05,SPOTIFY AB,\"59,99\"\n",
                   {"date": None, "desc": None, "amount": None})
    assert tr[0]["amount"] == 59.99, tr[0]
    tr_found, _ = analyse(tr)
    assert tr_found[0]["cycle"] == "monthly", tr_found

    assert parse_date("2025-03-04") == date(2025, 3, 4)
    assert parse_amount("(1.234,56)") == -1234.56, parse_amount("(1.234,56)")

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

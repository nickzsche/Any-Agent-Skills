#!/usr/bin/env python3
"""Build a monthly signup-cohort retention table from event rows.

Usage:
  python3 cohort_retention.py events.csv [--months 6]
  python3 cohort_retention.py --self-test

CSV columns: user_id,signup_date,activity_date   (YYYY-MM-DD)
A user is retained in month offset k if they have any activity in signup_month + k.
Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, datetime
from pathlib import Path


def ym_index(d: date) -> int:
    return d.year * 12 + (d.month - 1)


def parse_date(text: str) -> date:
    return datetime.strptime(text.strip(), "%Y-%m-%d").date()


def load_events(path: Path) -> list[tuple[str, date, date]]:
    events: list[tuple[str, date, date]] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = {c.strip().lower() for c in (reader.fieldnames or [])}
        needed = {"user_id", "signup_date", "activity_date"}
        if not needed <= fields:
            raise ValueError(f"CSV needs columns: {','.join(sorted(needed))}")
        for lineno, row in enumerate(reader, 2):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            try:
                signup = parse_date(row["signup_date"])
                activity = parse_date(row["activity_date"])
            except ValueError as exc:
                raise ValueError(f"line {lineno}: dates must be YYYY-MM-DD") from exc
            if not row.get("user_id"):
                raise ValueError(f"line {lineno}: user_id required")
            events.append((row["user_id"], signup, activity))
    if not events:
        raise ValueError("no events found")
    return events


def cohort_table(events: list[tuple[str, date, date]], max_months: int = 6) -> dict:
    signup_by_user: dict[str, date] = {}
    active: dict[str, set[int]] = {}
    for user, signup, activity in events:
        signup_by_user.setdefault(user, signup)
        active.setdefault(user, {ym_index(signup)})  # signup month counts as active
        if activity < signup:
            continue
        active.setdefault(user, set()).add(ym_index(activity))
    cohorts: dict[str, set[str]] = {}
    for user, signup in signup_by_user.items():
        key = f"{signup.year:04d}-{signup.month:02d}"
        cohorts.setdefault(key, set()).add(user)
    table: dict[str, dict] = {}
    for key in sorted(cohorts):
        users = cohorts[key]
        sizes = []
        for k in range(max_months + 1):
            retained = sum(1 for u in users if (ym_index(signup_by_user[u]) + k) in active.get(u, set()))
            sizes.append(retained)
        table[key] = {"size": len(users), "retained": sizes,
                      "rates": [r / len(users) * 100.0 for r in sizes]}
    return {"months": max_months, "cohorts": table}


def render(res: dict) -> str:
    months = res["months"]
    header = f"{'cohort':<8} {'users':>5}  " + " ".join(f"M{k:<6}" for k in range(months + 1))
    lines = [header]
    for key, row in res["cohorts"].items():
        rates = " ".join(f"{r:5.1f}%" for r in row["rates"])
        lines.append(f"{key:<8} {row['size']:>5}  {rates}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    def d(s):
        return parse_date(s)

    events = [
        ("u1", d("2027-01-10"), d("2027-01-10")),
        ("u1", d("2027-01-10"), d("2027-02-05")),
        ("u2", d("2027-01-12"), d("2027-01-20")),
        ("u3", d("2027-01-25"), d("2027-03-01")),
        ("u4", d("2027-02-02"), d("2027-02-03")),
        ("u4", d("2027-02-02"), d("2027-04-01")),
    ]
    res = cohort_table(events, max_months=3)
    jan = res["cohorts"]["2027-01"]
    assert jan["size"] == 3
    assert jan["retained"] == [3, 1, 1, 0], jan  # M0 all, M1 u1, M2 u3, M3 none
    assert abs(jan["rates"][1] - 33.3333) < 0.01
    feb = res["cohorts"]["2027-02"]
    assert feb["size"] == 1 and feb["retained"][0] == 1
    assert feb["retained"][2] == 1  # April is +2 from Feb
    assert "cohort" in render(res)
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--months", type=int, default=6)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.csv:
        ap.print_help()
        return 2
    if args.months < 0:
        print("error: --months must be >= 0", file=sys.stderr)
        return 2
    try:
        res = cohort_table(load_events(Path(args.csv)), args.months)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res))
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

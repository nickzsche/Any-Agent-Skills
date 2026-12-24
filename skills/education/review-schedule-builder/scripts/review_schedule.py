#!/usr/bin/env python3
"""Build a spaced review schedule from topics, mastery levels and an exam date.

Usage:
  python3 review_schedule.py topics.csv --exam 2027-01-15 [--start 2026-12-24] [--max-reviews 5]
  python3 review_schedule.py --self-test

CSV columns: topic,mastery  (mastery 1-5; 1 = weak, 5 = strong)
Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

FIRST_INTERVAL = {1: 1, 2: 2, 3: 4, 4: 7, 5: 10}


def parse_date(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d").date()


def load_topics(path: Path) -> list[tuple[str, int]]:
    topics: list[tuple[str, int]] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = {c.strip().lower() for c in (reader.fieldnames or [])}
        if not {"topic", "mastery"} <= fields:
            raise ValueError("CSV needs columns: topic,mastery")
        for lineno, row in enumerate(reader, 2):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            name = row.get("topic", "")
            try:
                mastery = int(row.get("mastery", ""))
            except ValueError as exc:
                raise ValueError(f"line {lineno}: mastery must be an integer 1-5") from exc
            if not name or not 1 <= mastery <= 5:
                raise ValueError(f"line {lineno}: topic non-empty and mastery 1-5 required")
            topics.append((name, mastery))
    return topics


def schedule(topics: list[tuple[str, int]], start: date, exam: date, max_reviews: int = 5) -> list[tuple[date, str, int]]:
    if exam < start:
        raise ValueError("exam date is before start date")
    events: list[tuple[date, str, int]] = []
    for name, mastery in topics:
        when = start
        interval = FIRST_INTERVAL.get(mastery, 1)
        for n in range(1, max_reviews + 1):
            if when > exam:
                break
            events.append((when, name, n))
            when = when + timedelta(days=interval)
            interval *= 2
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    return events


def render(events: list[tuple[date, str, int]]) -> str:
    if not events:
        return "no reviews scheduled"
    by_date: dict[date, list[tuple[str, int]]] = {}
    for d, name, n in events:
        by_date.setdefault(d, []).append((name, n))
    lines = []
    for d in sorted(by_date):
        entries = ", ".join(f"{name} (#{n})" for name, n in by_date[d])
        lines.append(f"{d.isoformat()}  {entries}")
    lines.append(f"{len(events)} reviews across {len(by_date)} days")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    topics = [("derivatives", 1), ("integrals", 3), ("limits", 5)]
    events = schedule(topics, date(2027, 1, 1), date(2027, 1, 10))
    deriv = [(d, n) for d, name, n in events if name == "derivatives"]
    assert deriv[0] == (date(2027, 1, 1), 1)
    assert deriv[1] == (date(2027, 1, 2), 2)  # interval 1 -> next day
    assert deriv[2] == (date(2027, 1, 4), 3)  # then +2 days
    integ = [(d, n) for d, name, n in events if name == "integrals"]
    assert integ[0] == (date(2027, 1, 1), 1)
    assert integ[1] == (date(2027, 1, 5), 2)  # +4 days
    limits = [(d, n) for d, name, n in events if name == "limits"]
    assert limits[0] == (date(2027, 1, 1), 1)
    # strong topic's second review falls past the exam, so only one review appears
    assert len(limits) == 1, limits
    text = render(events)
    assert "2027-01-01" in text and "reviews across" in text
    try:
        schedule([("x", 3)], date(2027, 1, 5), date(2027, 1, 1))
        raise AssertionError("exam before start must raise")
    except ValueError:
        pass
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--exam")
    ap.add_argument("--start", default=date.today().isoformat())
    ap.add_argument("--max-reviews", type=int, default=5)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.csv or not args.exam:
        ap.print_help()
        return 2
    try:
        topics = load_topics(Path(args.csv))
        events = schedule(topics, parse_date(args.start), parse_date(args.exam), args.max_reviews)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(events))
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

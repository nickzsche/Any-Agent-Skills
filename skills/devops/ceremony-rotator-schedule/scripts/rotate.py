#!/usr/bin/env python3
"""Rotate a recurring duty (on-call, demo, notes-taker) fairly across people.

Usage: python3 rotate.py --people Ana,Bora,Cem --weeks 4 [--start 2026-01-05] [--skip "Bora:1"] [--json]

`--skip "Name:week"` marks a week where that person cannot take the duty; the
next eligible person in rotation takes it and the skipped person keeps their
turn for the following week. `--seed` makes the shuffled start order reproducible.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random


def rotate(people: list[str], weeks: int, skips: set[tuple[str, int]]) -> list[list[str]]:
    """Round-robin by per-person 'last served' age: oldest wait goes next; a
    skipped person keeps their age and is served first when available again."""
    last = {p: 0 for p in people}  # week when last served (0 = never)
    order = {p: i for i, p in enumerate(people)}  # ties keep roster order
    assignments: list[list[str]] = []
    for week in range(1, weeks + 1):
        eligible = [p for p in people if (p, week) not in skips]
        if not eligible:
            assignments.append([])
            continue
        chosen = min(eligible, key=lambda p: (last[p], order[p]))
        last[chosen] = week
        assignments.append([chosen])
    return assignments


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--people", required=True, help="comma-separated names")
    ap.add_argument("--weeks", type=int, required=True)
    ap.add_argument("--start", default=None, help="first Monday, YYYY-MM-DD")
    ap.add_argument("--skip", action="append", default=[], help='Name:week, e.g. "Bora:1"')
    ap.add_argument("--seed", type=int, default=None, help="shuffle start order deterministically")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    people = [p.strip() for p in a.people.split(",") if p.strip()]
    if len(set(people)) != len(people):
        raise SystemExit("duplicate name in --people")
    skips: set[tuple[str, int]] = set()
    for s in a.skip:
        name, _, wk = s.rpartition(":")
        if name not in people:
            raise SystemExit(f"skip names unknown person: {s}")
        skips.add((name, int(wk)))
    if a.seed is not None:
        random.Random(a.seed).shuffle(people)

    if a.start:
        d = dt.date.fromisoformat(a.start)
        if d.weekday() != 0:
            raise SystemExit("--start must be a Monday")
    else:
        d = None
    weeks = rotate(people, a.weeks, skips)

    if a.json:
        out = [{"week": i + 1, "start": (d + dt.timedelta(weeks=i)).isoformat() if d else None,
                "assignee": w[0] if w else None} for i, w in enumerate(weeks)]
        print(json.dumps(out, indent=2))
        return 0
    print(f"{'Week':<6}{'Start':<12}{'On duty':<20}")
    print("-" * 38)
    for i, w in enumerate(weeks):
        start = (d + dt.timedelta(weeks=i)).isoformat() if d else "-"
        name = w[0] if w else "(no one available)"
        print(f"{i + 1:<6}{start:<12}{name}")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = rotate(["Ana", "Bora", "Cem"], 5, set())
    assert [w[0] for w in r] == ["Ana", "Bora", "Cem", "Ana", "Bora"], r
    r = rotate(["Ana", "Bora", "Cem"], 3, {("Ana", 1)})
    # Ana is skipped in week 1, so she is the most overdue and takes week 2
    assert [w[0] for w in r] == ["Bora", "Ana", "Cem"], r
    # Skip pushes the rotation so nobody serves twice before everyone once
    r = rotate(["A", "B", "C"], 6, {("A", 1)})
    flat = [w[0] for w in r]
    assert flat.count("A") == 2 and flat.count("B") == 2 and flat.count("C") == 2, flat
    r = rotate(["Ana"], 2, {("Ana", 1)})
    assert r == [[], ["Ana"]], r
    print("rotate self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

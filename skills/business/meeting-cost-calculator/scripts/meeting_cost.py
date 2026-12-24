#!/usr/bin/env python3
"""Cost of a meeting from attendee rates and duration.

Usage:
  python3 meeting_cost.py --attendees "alice:120,bob:90,carol:60" --minutes 30
  python3 meeting_cost.py --people 6 --rate 80 --minutes 45 --recurrence 52
  python3 meeting_cost.py --self-test
"""
from __future__ import annotations

import argparse
import sys


def parse_rates(arg: str | None, people: int | None, rate: float | None) -> list[tuple[str, float]]:
    if arg:
        out = []
        for part in arg.split(","):
            part = part.strip()
            if not part:
                continue
            name, _, val = part.partition(":")
            if not val:
                raise ValueError(f"attendee must be name:hourly_rate, got {part!r}")
            out.append((name.strip(), float(val)))
        if not out:
            raise ValueError("no attendees parsed")
        return out
    if people and rate is not None:
        return [(f"person{i + 1}", float(rate)) for i in range(people)]
    raise ValueError("provide --attendees or --people with --rate")


def compute(attendees: list[tuple[str, float]], minutes: float, recurrence: float) -> dict:
    per_minute = sum(r for _, r in attendees) / 60.0
    per_meeting = per_minute * minutes
    return {"people": len(attendees), "minutes": minutes, "per_meeting": per_meeting,
            "per_year": per_meeting * recurrence, "recurrence": recurrence,
            "attendees": attendees}


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = compute(parse_rates("alice:120,bob:90", None, None), 30, 52)
    assert abs(res["per_meeting"] - 105.0) < 1e-9, res
    assert abs(res["per_year"] - 5460.0) < 1e-9, res
    assert res["people"] == 2
    res2 = compute(parse_rates(None, 6, 80), 45, 12)
    assert abs(res2["per_meeting"] - 6 * 80 / 60 * 45) < 1e-9
    try:
        parse_rates("alice", None, None)
    except ValueError:
        pass
    else:
        raise AssertionError("bad attendee accepted")
    try:
        parse_rates(None, None, 80)
    except ValueError:
        pass
    else:
        raise AssertionError("missing people accepted")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--attendees", help="name:hourly_rate,name:rate,...")
    ap.add_argument("--people", type=int)
    ap.add_argument("--rate", type=float)
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--recurrence", type=float, default=52.0, help="meetings per year (default 52)")
    ap.add_argument("--currency", default="$")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    try:
        people = parse_rates(a.attendees, a.people, a.rate)
    except ValueError as e:
        ap.error(str(e))
    res = compute(people, a.minutes, a.recurrence)
    c = a.currency
    print(f"meeting          {res['people']} people x {a.minutes:g} min")
    for name, r in res["attendees"]:
        print(f"  {name:<12} {c}{r:g}/h -> {c}{r / 60 * a.minutes:,.2f}")
    print(f"per meeting      {c}{res['per_meeting']:,.2f}")
    print(f"per year ({a.recurrence:g})    {c}{res['per_year']:,.2f}")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

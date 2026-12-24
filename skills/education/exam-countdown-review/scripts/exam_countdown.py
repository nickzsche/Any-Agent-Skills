#!/usr/bin/env python3
"""Plan a spaced-repetition schedule for a fixed quiz date.

Usage: python3 exam_countdown.py --days 14 --items 200 [--sessions 4] [--retain 0.8] [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json
import math

# Standard intervals (days) for each review pass; a pass covers all due items.
INTERVALS = [1, 3, 7, 14, 30]


def plan(days: int, items: int, sessions: int = 4, retain: float = 0.8) -> dict:
    if days <= 0 or items <= 0 or sessions <= 0:
        raise ValueError("days, items and sessions must be positive")
    if not 0 < retain <= 1:
        raise ValueError("retain must be in (0, 1]")
    passes = [i for i in INTERVALS if i < days] + [days]
    per_day = items / days
    due_per_session = items * (1 - retain) / sessions
    return {
        "review_days": passes,
        "new_per_day": round(per_day, 1),
        "reviews_per_session": round(due_per_session, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int)
    ap.add_argument("--items", type=int)
    ap.add_argument("--sessions", type=int, default=4, help="review sessions per day, default 4")
    ap.add_argument("--retain", type=float, default=0.8, help="share of items still recalled, default 0.8")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    if a.days is None or a.items is None:
        raise SystemExit("--days and --items are required")
    try:
        r = plan(a.days, a.items, a.sessions, a.retain)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"review days: {', '.join(map(str, r['review_days']))}")
    print(f"new items per day: {r['new_per_day']}")
    print(f"reviews per session: {r['reviews_per_session']}")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = plan(14, 200)
    assert r["review_days"] == [1, 3, 7, 14] and r["new_per_day"] == 14.3, r
    assert r["reviews_per_session"] == 10.0
    assert plan(2, 10)["review_days"] == [1, 2]
    try:
        plan(0, 10)
        raise AssertionError("days 0 accepted")
    except ValueError:
        pass
    print("exam countdown self-test ok")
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

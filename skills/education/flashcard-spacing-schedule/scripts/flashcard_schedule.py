#!/usr/bin/env python3
"""Simulate SM-2 spaced repetition from a list of recall quality scores (0-5).

Usage:
  python3 flashcard_schedule.py --reviews 5,4,3,5,2,4 [--ease 2.5]
  python3 flashcard_schedule.py --self-test

Prints the interval after each review, the ease after each review and the cumulative
day on which each review falls. Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import sys

MIN_EASE = 1.3


def schedule(qualities: list[int], ease: float = 2.5) -> list[dict]:
    if not qualities or not 0 < ease:
        raise ValueError("provide at least one quality and ease > 0")
    if any(q < 0 or q > 5 for q in qualities):
        raise ValueError("quality scores must be integers 0-5")
    interval, reps, day, rows = 0, 0, 0, []
    for q in qualities:
        day += interval
        if q < 3:
            reps, interval = 0, 1
        else:
            reps += 1
            interval = 1 if reps == 1 else 6 if reps == 2 else round(interval * ease)
        ease = max(MIN_EASE, ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
        rows.append({"q": q, "interval": interval, "ease": ease, "day": day})
    return rows


def render(rows: list[dict]) -> str:
    lines = ["Review  Quality  Interval (days)  Ease   Falls on day"]
    for i, r in enumerate(rows, 1):
        lines.append(f"{i:>7}  {r['q']:>7}  {r['interval']:>15}  {r['ease']:.2f}  {r['day']:>13}")
    last = rows[-1]
    lines.append(f"Next review in {last['interval']} day(s); ease {last['ease']:.2f}.")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = schedule([5, 4, 3, 5, 2, 4])
    assert [r["interval"] for r in rows] == [1, 6, 16, 39, 1, 1]
    assert [r["day"] for r in rows] == [0, 1, 7, 23, 62, 63]
    assert abs(rows[0]["ease"] - 2.6) < 1e-9
    assert abs(rows[2]["ease"] - 2.46) < 1e-9
    assert abs(rows[4]["ease"] - 2.24) < 1e-9
    long = schedule([3] * 40)
    assert all(r["ease"] >= MIN_EASE for r in long)
    for bad in ([6], [], [-1]):
        try:
            schedule(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("flashcard_schedule: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reviews", help="comma-separated quality scores, oldest first")
    ap.add_argument("--ease", type=float, default=2.5)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    try:
        qs = [int(x) for x in a.reviews.split(",")] if a.reviews else []
        print(render(schedule(qs, a.ease)))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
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

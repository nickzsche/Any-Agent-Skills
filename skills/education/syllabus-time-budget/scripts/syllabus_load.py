#!/usr/bin/env python3
"""Compute total study hours a syllabus implies and the weekly load per course.

Usage:
  python3 syllabus_load.py --credits 6 --weeks 14 --study-per-credit 2 [--courses 4] [--json]
  python3 syllabus_load.py --self-test
"""
from __future__ import annotations

import argparse
import json

HOURS_PER_CREDIT = {"semester": 15, "quarter": 10, "ects": 28}


def load(credits: float, weeks: int, study_per_credit: float, courses: int = 1, system: str = "semester") -> dict:
    if credits <= 0 or weeks <= 0 or courses <= 0:
        raise ValueError("credits, weeks and courses must be > 0")
    if study_per_credit < 0:
        raise ValueError("study-per-credit must be >= 0")
    contact = credits * HOURS_PER_CREDIT[system]
    outside = credits * study_per_credit
    per_course = contact + outside
    total = per_course * courses
    return {
        "contact_hours": contact,
        "outside_hours": outside,
        "hours_per_course": per_course,
        "total_hours": total,
        "weekly_hours": round(total / weeks, 1),
        "weekly_outside": round(outside * courses / weeks, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--credits", type=float)
    ap.add_argument("--weeks", type=int)
    ap.add_argument("--study-per-credit", type=float, default=2.0, help="outside hours per credit per week")
    ap.add_argument("--courses", type=int, default=1)
    ap.add_argument("--system", choices=sorted(HOURS_PER_CREDIT), default="semester")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = load(3, 15, 2)
        assert r["contact_hours"] == 45 and r["outside_hours"] == 6, r
        assert r["total_hours"] == 51 and r["weekly_hours"] == 3.4, r
        four = load(3, 15, 2, courses=4)
        assert four["total_hours"] == 204 and four["weekly_hours"] == 13.6, four
        q = load(3, 10, 2, system="quarter")
        assert q["contact_hours"] == 30 and q["weekly_hours"] == 3.6, q
        e = load(6, 14, 2, system="ects")
        assert e["contact_hours"] == 168 and e["total_hours"] == 180, e
        try:
            load(0, 15, 2)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    missing = [k for k in ("credits", "weeks") if getattr(a, k) is None]
    if missing:
        ap.error("missing required args: " + ", ".join(missing))
    r = load(a.credits, a.weeks, a.study_per_credit, a.courses, a.system)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Syllabus load ({a.system}, {a.credits:g} credits, {a.courses} course(s))")
    print(f"contact hours     {r['contact_hours']:g} per course")
    print(f"outside hours     {r['outside_hours']:g} per course")
    print(f"total hours       {r['total_hours']:g}")
    print(f"weekly load       {r['weekly_hours']} h/week")
    print(f"  of which outside class {r['weekly_outside']} h/week")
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

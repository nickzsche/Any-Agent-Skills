#!/usr/bin/env python3
"""Attendance percentage per student against a minimum threshold.

CSV columns: student,date,status  (status: present/absent/excused/p/late).

Usage:
  python3 attendance_check.py attendance.csv [--min 75] [--json]
  python3 attendance_check.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict

PRESENT = {"present", "p", "yes", "y", "late", "l", "1", "true"}
ABSENT = {"absent", "a", "no", "n", "0", "false", "excused", "e"}


def analyse(rows: list[dict], minimum: float, count_excused: bool) -> dict:
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"present": 0, "absent": 0, "excused": 0, "unknown": 0})
    for r in rows:
        student = (r.get("student") or "").strip()
        if not student:
            continue
        s = (r.get("status") or "").strip().lower()
        if s == "excused" or s == "e":
            counts[student]["excused"] += 1
        elif s in PRESENT:
            counts[student]["present"] += 1
        elif s in ABSENT:
            counts[student]["absent"] += 1
        else:
            counts[student]["unknown"] += 1
    out = []
    for student, c in sorted(counts.items()):
        denom = c["present"] + c["absent"] + (c["excused"] if count_excused else 0)
        pct = round(100.0 * c["present"] / denom, 1) if denom else 0.0
        out.append({
            "student": student,
            "sessions": c["present"] + c["absent"] + c["excused"] + c["unknown"],
            "present": c["present"],
            "absent": c["absent"],
            "excused": c["excused"],
            "unknown": c["unknown"],
            "attendance_pct": pct,
            "below": pct < minimum,
        })
    return {
        "minimum_pct": minimum,
        "excused_counted": count_excused,
        "students": out,
        "below_minimum": [s for s in out if s["below"]],
        "unknown_statuses": sum(s["unknown"] for s in out),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", nargs="?")
    ap.add_argument("--min", type=float, default=75.0, dest="minimum")
    ap.add_argument("--count-excused", action="store_true",
                    help="count excused sessions in the denominator (default: excluded)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        rows = [
            {"student": "Ada", "date": "d1", "status": "present"},
            {"student": "Ada", "date": "d2", "status": "absent"},
            {"student": "Ada", "date": "d3", "status": "excused"},
            {"student": "Bob", "date": "d1", "status": "present"},
            {"student": "Bob", "date": "d2", "status": "P"},
            {"student": "Bob", "date": "d3", "status": "maybe"},
            {"student": "Cy", "date": "d1", "status": "absent"},
        ]
        res = analyse(rows, 75, False)
        by = {s["student"]: s for s in res["students"]}
        assert by["Ada"]["attendance_pct"] == 50.0 and by["Ada"]["below"], by["Ada"]
        assert by["Ada"]["sessions"] == 3 and by["Ada"]["excused"] == 1, by["Ada"]
        assert by["Bob"]["attendance_pct"] == 100.0 and by["Bob"]["unknown"] == 1, by["Bob"]
        assert by["Cy"]["attendance_pct"] == 0.0
        res2 = analyse(rows, 75, True)
        by2 = {s["student"]: s for s in res2["students"]}
        assert by2["Ada"]["attendance_pct"] == 33.3, by2["Ada"]
        assert res["unknown_statuses"] == 1
        print("self-test ok")
        return 0

    if not a.csv_path:
        ap.error("csv path is required")
    with open(a.csv_path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    res = analyse(rows, a.minimum, a.count_excused)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Attendance check: {a.csv_path} (min {a.minimum:g}%, excused {'counted' if a.count_excused else 'excluded'})")
        print(f"{'student':<20}{'sessions':>9}{'present':>8}{'absent':>7}{'excused':>8}{'pct':>7}")
        for s in res["students"]:
            flag = "  BELOW" if s["below"] else ""
            print(f"{s['student']:<20}{s['sessions']:>9}{s['present']:>8}{s['absent']:>7}{s['excused']:>8}{s['attendance_pct']:>7.1f}{flag}")
        print(f"below minimum {len(res['below_minimum'])}")
        if res["unknown_statuses"]:
            print(f"unrecognised statuses {res['unknown_statuses']} (counted in sessions, not in percentage)")
    return 1 if res["below_minimum"] else 0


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

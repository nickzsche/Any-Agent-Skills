#!/usr/bin/env python3
"""Find the meeting hours that work for participants in several time zones.

Usage:
  python3 meeting_window.py --zones Europe/Istanbul,America/New_York,Asia/Tokyo \
      [--early 9] [--late 18] [--length 1]
  python3 meeting_window.py --self-test

Prints each zone's local hours for the overlapping window, or the best compromise
(widest overlap) when there is none. Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

HOUR = timedelta(hours=1)


def overlap(zones: list[str], early: int, late: int, length: int, day: str = "2026-06-15") -> dict:
    tz = []
    for z in zones:
        try:
            tz.append(ZoneInfo(z))
        except ZoneInfoNotFoundError:
            raise ValueError(f"unknown time zone '{z}'")
    if not tz or early >= late or length <= 0 or length > late - early:
        raise ValueError("need zones, early < late, and 0 < length <= window")
    base = datetime(2000, 1, 1, tzinfo=timezone.utc)  # any instant; replaced per zone below
    # candidate starts in the first zone's business hours, 30-minute grid
    day_start = datetime.fromisoformat(day + "T00:00").replace(tzinfo=tz[0])
    candidates = []
    for slot in range(early * 2, (late - length) * 2 + 1):
        start_local = day_start + timedelta(minutes=30 * slot)
        start = start_local.astimezone(timezone.utc)
        ok, locals_ = True, []
        for z in tz:
            s = start.astimezone(z)
            e = (start + length * HOUR).astimezone(z)
            ok = ok and early <= s.hour and (e.hour + (1 if e.minute else 0)) <= late and s.date() == e.date()
            locals_.append(s)
        candidates.append({"start": start, "ok": ok, "locals": locals_})
    full = [c for c in candidates if c["ok"]]
    # compromise: the slot where the most zones are inside their hours, earliest on ties
    scored = max(candidates, key=lambda c: (sum(_in_hours(c, z, early, late, length) for z in tz), -c["start"].timestamp()))
    return {"zones": zones, "tz": tz, "early": early, "late": late, "full": full, "partial": scored,
            "partial_ok": sum(_in_hours(scored, z, early, late, length) for z in tz)}


def fmt(dt: datetime) -> str:
    return f"{dt:%H:%M}"


def _in_hours(c: dict, z: ZoneInfo, early: int, late: int, length: int) -> bool:
    s = c["start"].astimezone(z)
    e = (c["start"] + length * HOUR).astimezone(z)
    return early <= s.hour and (e.hour + (1 if e.minute else 0)) <= late and s.date() == e.date()


def render(r: dict, length: int) -> str:
    if r["full"]:
        lines = [f"{len(r['full'])} slot(s) fit everyone's business hours:"]
        for label, c in (("Earliest", r["full"][0]), ("Latest", r["full"][-1])):
            lines.append(f"  {label:<8} " + " | ".join(f"{z} {fmt(c['start'].astimezone(z))}" for z in r["tz"]))
        return "\n".join(lines)
    c = r["partial"]
    lines = [f"No slot fits everyone. Best compromise ({r['partial_ok']} of {len(r['tz'])} zones in hours):"]
    lines.append("  " + " | ".join(f"{z} {fmt(c['start'].astimezone(z))}" for z in r["tz"]))
    for z in r["tz"]:
        if not _in_hours(c, z, r["early"], r["late"], length):
            lines.append(f"  outside hours: {z}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = overlap(["Europe/Istanbul", "Asia/Riyadh"], 9, 18, 1, day="2026-06-15")
    assert r["full"], "same-offset zones must overlap fully"
    assert fmt(r["full"][0]["start"].astimezone(r["tz"][0])) == "09:00"
    assert len(r["full"]) == 17  # 09:00..17:00 inclusive starts on a 30-min grid for a 1h meeting
    r = overlap(["Europe/Istanbul", "America/New_York"], 9, 18, 1, day="2026-06-15")
    # Istanbul 09:00-18:00 is 02:00-11:00 New York; overlap 09-11 NY = 16-18 Istanbul
    assert r["full"], "7h gap leaves a 2h window"
    assert fmt(r["full"][0]["start"].astimezone(r["tz"][0])) == "16:00"
    assert fmt(r["full"][0]["start"].astimezone(r["tz"][1])) == "09:00"
    assert len(r["full"]) == 3
    r = overlap(["Asia/Tokyo", "America/Sao_Paulo"], 9, 18, 1, day="2026-06-15")
    assert not r["full"], "12h gap (UTC+9 vs UTC-3) cannot overlap in business hours"
    assert 0 <= r["partial_ok"] < 2
    for bad in (lambda: overlap(["Mars/Olympus"], 9, 18, 1), lambda: overlap([], 9, 18, 1),
                lambda: overlap(["UTC"], 18, 9, 1), lambda: overlap(["UTC"], 9, 18, 0)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("meeting_window: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zones", help="comma-separated IANA names")
    ap.add_argument("--early", type=int, default=9)
    ap.add_argument("--late", type=int, default=18)
    ap.add_argument("--length", type=int, default=1, help="meeting length in hours")
    ap.add_argument("--day", default="2026-06-15", help="date to evaluate, for DST accuracy")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.zones:
        ap.error("--zones is required")
    try:
        r = overlap([z.strip() for z in a.zones.split(",")], a.early, a.late, a.length, a.day)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(render(r, a.length))
    return 0 if r["full"] else 1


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

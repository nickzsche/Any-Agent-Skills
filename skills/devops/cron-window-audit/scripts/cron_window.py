#!/usr/bin/env python3
"""List crontab entries whose next run falls on a weekend, outside business hours,
or more often than a floor.

Usage:
  python3 cron_calendar_check.py --crontab crontab.txt [--weekend] [--hours 9-17] [--min-interval 60]
  crontab -l | python3 cron_calendar_check.py
  python3 cron_calendar_check.py --self-test

Exit 0 when clean, 1 when something is flagged, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta


def parse_field(field: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in field.split(","):
        step = 1
        if "/" in part:
            part, step = part.split("/", 1)
            step = int(step)
        if part == "*":
            seq = list(range(lo, hi + 1))
        elif "-" in part:
            x, y = part.split("-", 1)
            seq = list(range(int(x), int(y) + 1))
        else:
            seq = [int(part)]
        out.update(n for n in seq[::step] if lo <= n <= hi)
    return out


def next_runs(minute: str, hour: str, dom: str, month: str, dow: str, start: datetime, count: int = 8) -> list[datetime]:
    ms, hs, ds, mos, dows = (parse_field(minute, 0, 59), parse_field(hour, 0, 23), parse_field(dom, 1, 31),
                             parse_field(month, 1, 12), parse_field(dow, 0, 7))
    dows = {d % 7 for d in dows}  # cron: 0 and 7 = Sunday
    runs, t = [], start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    while len(runs) < count:
        # Python weekday(): Monday=0 .. Sunday=6; cron: Sunday=0 .. Saturday=6
        if t.minute in ms and t.hour in hs and t.day in ds and t.month in mos and (t.weekday() + 1) % 7 in dows:
            runs.append(t)
        t += timedelta(minutes=1)
        if t - start > timedelta(days=400):
            break
    return runs


def check(lines: list[str], weekend: bool = False, hours: tuple[int, int] | None = None,
          min_interval: int | None = None) -> list[str]:
    flags = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or (s.startswith("@") and " " in s):
            continue
        parts = s.split()
        if len(parts) < 5:
            continue
        mi, h, dom, mon, dow = parts[:5]
        try:
            runs = next_runs(mi, h, dom, mon, dow, datetime(2026, 1, 1))
        except ValueError:
            flags.append(f"unparseable: {s}")
            continue
        if not runs:
            flags.append(f"never runs (within 400 days): {s}")
            continue
        bad = [r for r in runs if (weekend and r.weekday() >= 5)
               or (hours and not (hours[0] <= r.hour < hours[1]))]
        if bad:
            flags.append(f"outside window: {s} — next {bad[0]:%Y-%m-%d %H:%M %a}")
        if min_interval and len(runs) > 1:
            gap = min(b - a for a, b in zip(runs, runs[1:]))
            if gap < timedelta(minutes=min_interval):
                flags.append(f"interval {gap} < {min_interval} min: {s}")
    return flags


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crontab", help="file; stdin if omitted")
    ap.add_argument("--weekend", action="store_true", help="flag runs on Saturday/Sunday")
    ap.add_argument("--hours", help="allowed window HH-HH, e.g. 9-17")
    ap.add_argument("--min-interval", type=int, help="flag schedules tighter than this many minutes")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        lines = ["# comment", "*/5 * * * * /opt/poll.sh", "0 9 * * 1 /opt/report.sh"]
        assert check(lines, True, None, None) == []
        # a daily job lands on a Saturday within its first 8 runs
        assert "outside window" in check(["0 3 * * * /x"], True, None, None)[0]
        # cron dow 6 = Saturday (7 = Sunday); 2026-01-03 is a Saturday
        assert check(["0 3 * * 6 /x"], True, None, None)[0].startswith("outside window")
        assert check(["0 3 * * 7 /x"], True, None, None)[0].startswith("outside window")
        assert "Sat" in check(["0 3 * * 6 /x"], True, None, None)[0]
        assert check(["0 9 * * 1 /x"], None, (9, 17), None) == []
        assert check(["0 7 * * * /x"], None, (9, 17), None)[0].startswith("outside window")
        assert check(["*/5 * * * * /x"], None, None, 60)[0].startswith("interval")
        assert check(["0 3 * * * /x"], None, None, 60) == []
        assert check(["bad line"], None, None, None) == []
        print("cron_calendar_check: self-test passed")
        return 0
    hours: tuple[int, int] | None = None
    if a.hours:
        lo, hi = a.hours.split("-")
        hours = (int(lo), int(hi))
    text = open(a.crontab).read() if a.crontab else sys.stdin.read()
    flags = check(text.splitlines(), a.weekend, hours, a.min_interval)
    print("\n".join(flags) if flags else "OK: no schedules flagged")
    return 1 if flags else 0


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

#!/usr/bin/env python3
"""Audit a crontab: too-frequent jobs, duplicate schedules, jobs that never fire,
runs on weekends or outside an hour window, and unescaped % in commands.

Usage:
  python3 cron_audit.py crontab.txt [--max-per-day 96] [--min-interval 60]
                        [--weekend] [--hours 9-17] [--json]
  crontab -l | python3 cron_audit.py -
  python3 cron_audit.py --self-test

Exit 0 when nothing is flagged, 1 when something is, 2 on bad input.
Day matching follows crontab(5): when day-of-month AND day-of-week are both
restricted, the job runs when EITHER matches.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta

MACROS = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
    "@reboot": None,
}
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
DAYS = {d: i for i, d in enumerate("sun mon tue wed thu fri sat".split())}
ENV = re.compile(r"^[A-Za-z_]\w*\s*=")
# 28 years = one full weekday/leap cycle, so the result does not depend on today
CALENDAR = [date(2000, 1, 1) + timedelta(days=i) for i in range(10227)]


def expand(field: str, lo: int, hi: int, names: dict[str, int] | None = None) -> set[int]:
    def num(s: str) -> int:
        return (names or {}).get(s.lower()) if s.lower() in (names or {}) else int(s)

    out: set[int] = set()
    try:
        for part in field.split(","):
            rng, slash, s = part.partition("/")
            step = int(s) if slash else 1
            if rng == "*":
                start, end = lo, hi
            elif "-" in rng:
                a, b = rng.split("-", 1)
                start, end = num(a), num(b)
            else:
                start = num(rng)
                end = hi if slash else start
            if start < lo or end > hi or start > end or step < 1:
                raise ValueError
            out.update(range(start, end + 1, step))
    except ValueError:
        raise ValueError(f"bad field {field}") from None
    return out


def run_days(dom: str, month: str, dow: str) -> list[date]:
    doms, months = expand(dom, 1, 31), expand(month, 1, 12, MONTHS)
    dows = {d % 7 for d in expand(dow, 0, 7, DAYS)}  # 0 and 7 are both Sunday
    either = not dom.startswith("*") and not dow.startswith("*")
    out = []
    for d in CALENDAR:
        if d.month not in months:
            continue
        a, b = d.day in doms, d.isoweekday() % 7 in dows
        if (a or b) if either else (a and b):
            out.append(d)
    return out


def min_gap(times: list[int], days: list[date]) -> int | None:
    """Smallest number of minutes between two consecutive runs."""
    gaps = [b - a for a, b in zip(times, times[1:])]
    if len(days) > 1:
        nearest = min((b - a).days for a, b in zip(days, days[1:]))
        gaps.append(nearest * 1440 - times[-1] + times[0])
    return min(gaps) if gaps else None


def in_window(hour: int, window: tuple[int, int]) -> bool:
    lo, hi = window
    return lo <= hour < hi if lo < hi else hour >= lo or hour < hi


def parse_window(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", text)
    if not m or int(m[1]) > 23 or int(m[2]) > 24 or m[1] == m[2]:
        raise argparse.ArgumentTypeError(f"'{text}' is not HH-HH, e.g. 9-17 or 22-6")
    return int(m[1]), int(m[2])


def audit(text: str, max_per_day: int = 96, min_interval: int | None = None,
          weekend: bool = False, hours: tuple[int, int] | None = None) -> list[dict]:
    rows: list[dict] = []
    seen: dict[tuple, int] = {}
    for n, line in enumerate(text.splitlines(), 1):
        raw = line.strip()
        if not raw or raw.startswith("#") or ENV.match(raw):
            continue
        problems: list[str] = []
        row = {"line": n, "raw": raw, "per_day": None, "problems": problems}
        rows.append(row)
        spec = raw
        if raw.startswith("@"):
            macro, _, cmd = raw.partition(" ")
            if macro not in MACROS:
                problems.append(f"unknown macro {macro}")
                continue
            if MACROS[macro] is None:
                problems.append("runs only at boot, not on a schedule")
                continue
            spec = f"{MACROS[macro]} {cmd}"
        fields = spec.split(None, 5)
        if len(fields) < 6:
            problems.append("expected 5 schedule fields + command")
            continue
        minute, hour, dom, month, dow, cmd = fields
        try:
            mins, hrs = sorted(expand(minute, 0, 59)), sorted(expand(hour, 0, 23))
            days = run_days(dom, month, dow)
        except ValueError as e:
            problems.append(str(e))
            continue
        if not days:
            problems.append("never runs: no such date")
            continue
        times = [h * 60 + m for h in hrs for m in mins]
        row["per_day"] = len(times)
        if len(times) > max_per_day:
            problems.append(f"fires {len(times)}x/day (> {max_per_day})")
        gap = min_gap(times, days)
        if min_interval and gap is not None and gap < min_interval:
            problems.append(f"runs {gap} min apart (< {min_interval})")
        if weekend and any(d.weekday() >= 5 for d in days):
            problems.append("runs on a weekend")
        outside = [h for h in hrs if hours and not in_window(h, hours)]
        if outside:
            problems.append(f"runs outside {hours[0]}-{hours[1]}h (first at {outside[0]:02d}:{mins[0]:02d})")
        if not dom.startswith("*") and not dow.startswith("*"):
            problems.append("day-of-month and day-of-week both set: cron runs when EITHER matches")
        if re.search(r"(?<!\\)%", cmd):
            problems.append("unescaped % in command: cron cuts the command there, write \\%")
        key = (tuple(times), tuple(days))
        if key in seen:
            problems.append(f"same schedule as line {seen[key]}")
        seen.setdefault(key, n)
    return rows


def self_test() -> int:
    import io
    assert _file_error(FileNotFoundError(2, "No such file or directory", "x"), out=io.StringIO()) == 2

    def probs(line: str, **kw) -> list[str]:
        return audit(line, **kw)[0]["problems"]

    assert expand("*/15", 0, 59) == {0, 15, 30, 45}
    assert expand("1-3", 0, 5) == {1, 2, 3}
    assert expand("2/10", 0, 59) == {2, 12, 22, 32, 42, 52}
    # the step belongs to its own list item only
    assert expand("5,*/30", 0, 59) == {0, 5, 30}
    assert expand("mon-fri", 0, 7, DAYS) == {1, 2, 3, 4, 5}

    rows = audit("PATH=/bin\n# c\n*/5 * * * * a\n*/5 * * * * b\n0 0 * * * c\n@daily d\n")
    assert [r["per_day"] for r in rows] == [288, 288, 1, 1]  # 24*60/5 = 288
    assert rows[1]["problems"][-1] == "same schedule as line 3"
    assert rows[2]["problems"] == [] and rows[3]["problems"] == ["same schedule as line 5"]

    # crontab(5): "0 9 13 * 5" = every 13th plus every Friday, not only Friday 13th.
    # January 2000 (Jan 1 was a Saturday): Fridays 7, 14, 21, 28 plus Thursday 13.
    jan = [d.day for d in run_days("13", "*", "5") if (d.year, d.month) == (2000, 1)]
    assert jan == [7, 13, 14, 21, 28], jan
    # a leading * keeps AND semantics: Saturdays only
    assert {d.isoweekday() for d in run_days("*", "*", "6")} == {6}
    # 28 years hold 7 leap days; Feb 30 does not exist
    assert len(run_days("29", "2", "*")) == 7
    assert probs("0 0 30 2 * x") == ["never runs: no such date"]

    # Sunday is 0 and 7; a weekday-only job is clean
    for sun in ("0", "7", "sun"):
        assert probs(f"0 3 * * {sun} x", weekend=True) == ["runs on a weekend"]
    assert probs("0 3 * * 1-5 x", weekend=True) == []
    # a monthly job reaches a weekend sooner or later
    assert probs("0 3 1 * * x", weekend=True) == ["runs on a weekend"]
    # window end is exclusive, and may wrap midnight
    assert probs("0 16 * * * x", hours=(9, 17)) == []
    assert probs("0 17 * * * x", hours=(9, 17)) == ["runs outside 9-17h (first at 17:00)"]
    assert probs("0 23 * * * x", hours=(22, 6)) == []
    # 23:50 -> 00:10 is 20 min across midnight; "*/45" fires at :00 and :45 -> 15 min
    assert probs("10,50 0,23 * * * x", min_interval=30) == ["runs 20 min apart (< 30)"]
    assert probs("*/45 * * * * x", min_interval=30) == ["runs 15 min apart (< 30)"]
    assert "unescaped %" in probs("0 1 * * * date +%F")[0]
    assert probs(r"0 1 * * * date +\%F") == []
    # malformed input
    assert probs("nonsense line") == ["expected 5 schedule fields + command"]
    assert probs("61 * * * * x") == ["bad field 61"]
    assert probs("*/x * * * * x") == ["bad field */x"]
    assert probs("@fortnightly x") == ["unknown macro @fortnightly"]
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", help="crontab file, or - for stdin")
    ap.add_argument("--max-per-day", type=int, default=96)
    ap.add_argument("--min-interval", type=int, metavar="MIN", help="flag runs closer together than this")
    ap.add_argument("--weekend", action="store_true", help="flag jobs that can run on Saturday/Sunday")
    ap.add_argument("--hours", type=parse_window, metavar="HH-HH", help="allowed start hours, end exclusive")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.path:
        ap.error("path is required (- for stdin)")
    if a.path == "-":
        text = sys.stdin.read()
    else:
        with open(a.path, encoding="utf-8") as f:
            text = f.read()
    rows = audit(text, a.max_per_day, a.min_interval, a.weekend, a.hours)
    flagged = [r for r in rows if r["problems"]]
    if a.json:
        print(json.dumps({"entries": rows, "flagged": len(flagged)}, indent=2))
    else:
        print(f"Crontab audit ({a.path})")
        print(f"entries   {len(rows)}")
        print(f"flagged   {len(flagged)}")
        for r in flagged:
            print(f"  ! line {r['line']}: {r['raw']}")
            for p in r["problems"]:
                print(f"      {p}")
    return 1 if flagged else 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))

#!/usr/bin/env python3
"""Audit a crontab for schedules that fire too often, duplicate entries, or
macros, without needing croniter.

Usage:
  python3 cron_audit.py crontab.txt [--max-per-day 96] [--json]
  python3 cron_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys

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


def expand(field: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in field.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            step = int(s)
        if part == "*":
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            start, end = int(a), int(b)
        else:
            start = int(part)
            end = hi if s_present(field) else start
        if start < lo or end > hi or start > end or step < 1:
            raise ValueError(f"bad field {field}")
        out.update(range(start, end + 1, step))
    return out


def s_present(field: str) -> bool:
    return "/" in field and "-" not in field


def parse_line(line: str) -> dict | None:
    raw = line.strip()
    if not raw or raw.startswith("#"):
        return None
    if raw.startswith("@"):
        macro, _, cmd = raw.partition(" ")
        if macro not in MACROS:
            return {"error": f"unknown macro {macro}", "raw": raw}
        if MACROS[macro] is None:
            return {"macro": macro, "cmd": cmd, "per_day": None, "raw": raw}
        raw = MACROS[macro] + " " + cmd
        macro_name = macro
    else:
        macro_name = None
    if raw.startswith("MAILTO") or raw.startswith("PATH") or raw.startswith("SHELL"):
        return None
    fields = raw.split(None, 5)
    if len(fields) < 6:
        return {"error": "expected 5 schedule fields + command", "raw": line.strip()}
    minute, hour, dom, month, dow, cmd = fields
    try:
        mins = expand(minute, 0, 59)
        hours = expand(hour, 0, 23)
        expand(dom, 1, 31)
        expand(month, 1, 12)
        expand(dow, 0, 7)
    except ValueError as e:
        return {"error": str(e), "raw": line.strip()}
    per_day = len(mins) * len(hours)
    return {
        "schedule": " ".join(fields[:5]),
        "cmd": cmd,
        "per_day": per_day,
        "macro": macro_name,
        "raw": line.strip(),
    }


def audit(text: str, max_per_day: int) -> list[dict]:
    rows: list[dict] = []
    seen: dict[str, dict] = {}
    for line in text.splitlines():
        parsed = parse_line(line)
        if parsed is None:
            continue
        problems = []
        if "error" in parsed:
            problems.append(parsed["error"])
        else:
            if parsed["per_day"] is not None and parsed["per_day"] > max_per_day:
                problems.append(f"fires {parsed['per_day']}x/day (> {max_per_day})")
            if parsed.get("macro") == "@reboot":
                problems.append("runs only at boot, not on a schedule")
            key = parsed["schedule"] if "schedule" in parsed else None
            if key:
                if key in seen:
                    problems.append("duplicate schedule (another job at the same time)")
                seen[key] = parsed
        parsed["problems"] = problems
        rows.append(parsed)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--max-per-day", type=int, default=96)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert expand("*/15", 0, 59) == {0, 15, 30, 45}
        assert expand("0", 0, 59) == {0}
        assert expand("1-3", 0, 5) == {1, 2, 3}
        assert expand("1,5", 0, 59) == {1, 5}
        assert expand("2/10", 0, 59) == {2, 12, 22, 32, 42, 52}, expand("2/10", 0, 59)
        rows = audit("# c\n*/5 * * * * a\n*/5 * * * * b\n0 3 * * * c\n@daily d\n", 96)
        assert len(rows) == 4, rows
        assert rows[0]["per_day"] == 288 and any("288x/day" in p for p in rows[0]["problems"])
        assert any("duplicate" in p for p in rows[1]["problems"]), rows[1]
        assert rows[2]["problems"] == [] and rows[3]["per_day"] == 1
        bad = audit("nonsense line\n", 96)
        assert bad and "error" in bad[0]
        print("self-test ok")
        return 0

    if not a.path:
        ap.error("path is required")
    rows = audit(open(a.path, encoding="utf-8").read(), a.max_per_day)
    flagged = [r for r in rows if r["problems"]]
    if a.json:
        print(json.dumps({"entries": rows, "flagged": len(flagged)}, indent=2))
    else:
        print(f"Crontab audit ({a.path})")
        print(f"entries   {len(rows)}")
        print(f"flagged   {len(flagged)}")
        for r in flagged:
            print(f"  ! {r['raw']}")
            for p in r["problems"]:
                print(f"      {p}")
    return 1 if flagged else 0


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

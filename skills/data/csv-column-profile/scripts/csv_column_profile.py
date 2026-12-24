#!/usr/bin/env python3
"""Profile a CSV column by column: types, nulls, distinct counts, ranges, top values.

Usage:
  python3 csv_column_profile.py data.csv [--top 3] [--json]
  python3 csv_column_profile.py --self-test

Exit 0 on success, 2 on unreadable or empty CSV.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter

INT_RE = re.compile(r"^[+-]?\d+$")
FLOAT_RE = re.compile(r"^[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BOOLS = {"true", "false", "yes", "no", "0", "1"}


def guess_type(values: list[str]) -> str:
    if not values:
        return "empty"
    if all(INT_RE.match(v) for v in values):
        return "integer"
    if all(FLOAT_RE.match(v) for v in values):
        return "float"
    if all(DATE_RE.match(v) for v in values):
        return "date"
    if all(v.lower() in BOOLS for v in values):
        return "bool"
    return "text"


def profile(rows: list[dict[str, str]], top: int = 3) -> list[dict]:
    if not rows:
        return []
    fields = list(rows[0].keys())
    total = len(rows)
    out = []
    for col in fields:
        raw = [r.get(col) or "" for r in rows]
        present = [v for v in raw if v != ""]
        nulls = total - len(present)
        col_type = guess_type(present)
        counts = Counter(present)
        info = {"column": col, "type": col_type, "nulls": nulls,
                "null_pct": (nulls / total * 100) if total else 0.0,
                "distinct": len(counts),
                "top": counts.most_common(top),
                "min": None, "max": None, "mean": None}
        if col_type in ("integer", "float") and present:
            nums = [int(v) if col_type == "integer" else float(v) for v in present]
            info["min"], info["max"], info["mean"] = min(nums), max(nums), sum(nums) / len(nums)
        elif col_type == "date" and present:
            info["min"], info["max"] = min(present), max(present)
        if col_type == "text" and present:
            info["min"] = min(present)
            info["max"] = max(present)
        if not present:
            info["type"] = "empty"
        out.append(info)
    return out


def render(profiles: list[dict], total_rows: int) -> str:
    if not profiles:
        return "no columns found"
    lines = [f"{total_rows} row(s), {len(profiles)} column(s)"]
    for p in profiles:
        rng = ""
        if p["min"] is not None and p["type"] in ("integer", "float"):
            rng = f" min={p['min']:g} max={p['max']:g} mean={p['mean']:.2f}"
        elif p["min"] is not None:
            rng = f" min={p['min']} max={p['max']}"
        top = ", ".join(f"{v!r} x{n}" for v, n in p["top"])
        lines.append(
            f"{p['column']}: {p['type']} nulls={p['nulls']} ({p['null_pct']:.0f}%) "
            f"distinct={p['distinct']}{rng} top=[{top}]"
        )
    return "\n".join(lines)


SAMPLE_ROWS = [
    {"id": "1", "city": "Istanbul", "amount": "12.5", "paid": "true", "date": "2026-01-05"},
    {"id": "2", "city": "Ankara", "amount": "30", "paid": "false", "date": "2026-01-05"},
    {"id": "3", "city": "Istanbul", "amount": "", "paid": "true", "date": "2026-02-01"},
    {"id": "4", "city": "", "amount": "7.25", "paid": "true", "date": "2026-01-20"},
]


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    prof = {p["column"]: p for p in profile(SAMPLE_ROWS)}
    assert prof["id"]["type"] == "integer" and prof["id"]["distinct"] == 4
    assert prof["id"]["min"] == 1 and prof["id"]["max"] == 4 and prof["id"]["mean"] == 2.5
    assert prof["city"]["type"] == "text" and prof["city"]["nulls"] == 1
    assert prof["city"]["top"][0] == ("Istanbul", 2)
    assert prof["amount"]["type"] == "float" and prof["amount"]["nulls"] == 1
    assert abs(prof["amount"]["mean"] - (12.5 + 30 + 7.25) / 3) < 1e-9
    assert prof["paid"]["type"] == "bool" and prof["paid"]["distinct"] == 2
    assert prof["date"]["type"] == "date" and prof["date"]["min"] == "2026-01-05"
    all_null = profile([{"a": ""}, {"a": ""}])
    assert all_null[0]["type"] == "empty" and all_null[0]["nulls"] == 2
    assert profile([]) == []
    out = render(list(prof.values()), len(SAMPLE_ROWS))
    assert "4 row(s), 5 column(s)" in out and "city: text nulls=1" in out
    assert render([], 0) == "no columns found"
    assert json.loads(json.dumps(prof))["id"]["mean"] == 2.5
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("csv path required (or --self-test)")
    try:
        with open(args.path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except (OSError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not rows:
        print("error: no data rows", file=sys.stderr)
        return 2
    profiles = profile(rows, args.top)
    if args.json:
        print(json.dumps(profiles, indent=2, default=str))
    else:
        print(render(profiles, len(rows)))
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

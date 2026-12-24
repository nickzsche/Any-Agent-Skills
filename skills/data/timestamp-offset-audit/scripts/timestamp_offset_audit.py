#!/usr/bin/env python3
"""Audit CSV timestamp columns for mixed UTC offsets or naive values.

Usage:
  python3 timestamp_offset_audit.py data.csv [--columns a,b] [--min-parsed 1]
  python3 timestamp_offset_audit.py --self-test

Exit 0 when every timestamp column uses one consistent offset (nothing naive),
1 when at least one column is naive or mixes offsets, 2 on usage/IO errors.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import datetime


def parse_ts(raw: str) -> datetime | None:
    s = raw.strip()
    if not s:
        return None
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def fmt_offset(dt: datetime) -> str:
    off = dt.strftime("%z")
    if not off:
        return "naive"
    return f"{off[:3]}:{off[3:]}"


def audit_rows(rows: list[dict[str, str]], columns: list[str] | None, min_parsed: int) -> list[dict]:
    if not rows:
        return []
    fields = list(rows[0].keys())
    candidates = columns if columns else fields
    reports = []
    for col in candidates:
        if col not in fields:
            raise ValueError(f"column not found: {col}")
        parsed = 0
        naive = 0
        offsets: Counter[str] = Counter()
        first = last = None
        for row in rows:
            dt = parse_ts(row.get(col) or "")
            if dt is None:
                continue
            parsed += 1
            first = dt if first is None or dt < first else first
            last = dt if last is None or dt > last else last
            if dt.tzinfo is None:
                naive += 1
            offsets[fmt_offset(dt)] += 1
        if parsed < min_parsed:
            continue
        problems = []
        if naive:
            problems.append("naive timestamps")
        if len(offsets) > 1:
            problems.append("mixed offsets")
        reports.append({
            "column": col, "parsed": parsed, "naive": naive,
            "offsets": dict(offsets), "first": first, "last": last,
            "problems": problems,
        })
    return reports


def render(reports: list[dict]) -> str:
    if not reports:
        return "no timestamp columns detected"
    lines = []
    for r in reports:
        offs = ",".join(f"{k}({v})" for k, v in sorted(r["offsets"].items()))
        status = "; ".join(r["problems"]) if r["problems"] else "ok"
        lines.append(
            f"{r['column']}: parsed={r['parsed']} naive={r['naive']} offsets={offs} "
            f"range={r['first'].isoformat()}..{r['last'].isoformat()} -> {status}"
        )
    bad = sum(1 for r in reports if r["problems"])
    lines.append(f"{len(reports)} timestamp column(s) checked, {bad} with problems")
    return "\n".join(lines)


def audit_csv(path: str, columns: list[str] | None, min_parsed: int) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    return audit_rows(rows, columns, min_parsed)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = [
        {"ts": "2026-03-01T10:00:00+03:00", "plain": "2026-03-01T10:00:00"},
        {"ts": "2026-03-01T07:30:00+00:00", "plain": "2026-03-02T08:00:00"},
        {"ts": "2026-03-01T11:00:00+03:00", "plain": "not a date"},
        {"ts": "", "plain": "2026-03-03T08:00:00"},
    ]
    rep = {r["column"]: r for r in audit_rows(rows, None, 1)}
    assert rep["ts"]["parsed"] == 3
    assert rep["ts"]["naive"] == 0
    assert rep["ts"]["offsets"] == {"+00:00": 1, "+03:00": 2}
    assert rep["ts"]["problems"] == ["mixed offsets"]
    assert rep["plain"]["parsed"] == 3 and rep["plain"]["naive"] == 3
    assert "naive timestamps" in rep["plain"]["problems"]
    # Z suffix normalizes to UTC, not naive
    z = parse_ts("2026-01-01T00:00:00Z")
    assert z is not None and fmt_offset(z) == "+00:00"
    # min_parsed filters sparse junk columns
    assert audit_rows(rows, ["ts"], 5) == []
    out = render([rep["ts"]])
    assert "mixed offsets" in out and "1 timestamp column(s) checked, 1 with problems" in out
    assert render([]) == "no timestamp columns detected"
    try:
        audit_rows(rows, ["missing"], 1)
        raise AssertionError("unknown column should raise")
    except ValueError:
        pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--columns", help="comma-separated column names (default: auto)")
    ap.add_argument("--min-parsed", type=int, default=1)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("csv path required (or --self-test)")
    cols = [c.strip() for c in args.columns.split(",") if c.strip()] if args.columns else None
    try:
        reports = audit_csv(args.path, cols, args.min_parsed)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(reports))
    return 1 if any(r["problems"] for r in reports) else 0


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

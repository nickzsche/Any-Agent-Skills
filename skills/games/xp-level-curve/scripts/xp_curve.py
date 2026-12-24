#!/usr/bin/env python3
"""Build an XP-per-level table and look up the level for a given total XP.

Usage:
  python3 xp_curve.py --max-level 10 --xp-first 100 --growth 1.15 [--json]
  python3 xp_curve.py --max-level 10 --xp-first 100 --growth 1.15 --lookup 5000
  python3 xp_curve.py --self-test
"""
from __future__ import annotations

import argparse
import json


def build(max_level: int, xp_first: int, growth: float) -> list[dict]:
    if max_level < 2:
        raise ValueError("max-level must be >= 2")
    if xp_first <= 0:
        raise ValueError("xp-first must be > 0")
    if growth <= 0:
        raise ValueError("growth must be > 0")
    rows = []
    total = 0
    for level in range(1, max_level + 1):
        if level > 1:
            total += round(xp_first * growth ** (level - 2))
        rows.append({"level": level, "total_xp": total,
                     "to_next": round(xp_first * growth ** (level - 1)) if level < max_level else 0})
    return rows


def level_for(total_xp: int, rows: list[dict]) -> int:
    level = rows[0]["level"]
    for r in rows:
        if total_xp >= r["total_xp"]:
            level = r["level"]
        else:
            break
    return level


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-level", type=int)
    ap.add_argument("--xp-first", type=int, help="XP needed to go from level 1 to 2")
    ap.add_argument("--growth", type=float)
    ap.add_argument("--lookup", type=int, help="total XP to convert into a level")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        rows = build(3, 100, 1.0)
        assert [r["total_xp"] for r in rows] == [0, 100, 200], rows
        assert rows[2]["to_next"] == 0, rows
        assert level_for(0, rows) == 1 and level_for(99, rows) == 1, rows
        assert level_for(100, rows) == 2 and level_for(150, rows) == 2, rows
        assert level_for(999, rows) == 3, rows
        grown = build(4, 100, 1.5)
        assert [r["total_xp"] for r in grown] == [0, 100, 250, 475], grown
        try:
            build(1, 100, 1.0)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    missing = [k for k in ("max_level", "xp_first", "growth") if getattr(a, k) is None]
    if missing:
        ap.error("missing required args: " + ", ".join(missing))
    rows = build(a.max_level, a.xp_first, a.growth)
    if a.json:
        out = {"levels": rows, "max_total_xp": rows[-1]["total_xp"]}
        if a.lookup is not None:
            out["lookup_xp"] = a.lookup
            out["lookup_level"] = level_for(a.lookup, rows)
        print(json.dumps(out, indent=2))
        return 0

    print(f"XP curve  (first {a.xp_first}, growth {a.growth:g})")
    print("level  total xp    to next")
    for r in rows:
        nxt = f"{r['to_next']}" if r["to_next"] else "-"
        print(f"{r['level']:>5}  {r['total_xp']:>9}  {nxt:>9}")
    if a.lookup is not None:
        print(f"\n{a.lookup} total XP -> level {level_for(a.lookup, rows)}")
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

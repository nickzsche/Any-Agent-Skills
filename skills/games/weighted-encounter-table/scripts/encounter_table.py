#!/usr/bin/env python3
"""Build a random encounter table from weighted entries and roll on it.

Usage:
  python3 encounter_table.py table.csv [--roll 3] [--seed 42] [--json]
  python3 encounter_table.py --self-test

CSV columns: weight,name,details (weight = positive integer or float).
Table order is preserved; weights need not sum to 100.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import io
import json
import random
import sys


def build(rows: list[dict]) -> list[tuple[int, str, str]]:
    table, total = [], 0.0
    for r in rows:
        w = float(r["weight"])
        if w <= 0:
            raise ValueError(f"weight must be > 0 for '{r['name']}'")
        total += w
        table.append((total, r["name"], r.get("details", "")))
    return table


def pick(table: list, rng: random.Random) -> dict:
    x = rng.random() * table[-1][0]
    cum, name, details = table[bisect.bisect_right([t[0] for t in table], x)]
    return {"name": name, "details": details}


def read_rows(text: str) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(text)))
    rows = [r for r in rows if any((v or "").strip() for v in r.values())]
    if not rows or not {"weight", "name"}.issubset(rows[0]):
        raise ValueError("CSV needs columns: weight,name[,details]")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--roll", type=int, default=1)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        text = "weight,name,details\n1,Goblin,2d4\n3,Orc,1d6\n6,Dragon,boss\n"
        table = build(read_rows(text))
        rng = random.Random(1)
        picks = [pick(table, rng) for _ in range(200)]
        dragons = sum(p["name"] == "Dragon" for p in picks)
        assert 100 <= dragons <= 140, dragons  # 6/10 of rolls
        assert pick(build(read_rows(text)), random.Random(5)) == pick(build(read_rows(text)), random.Random(5))
        print("self-test ok")
        return 0

    try:
        text = open(args.file).read() if args.file else sys.stdin.read()
        table = build(read_rows(text))
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    rng = random.Random(args.seed)
    rolls = [pick(table, rng) for _ in range(args.roll)]
    if args.json:
        print(json.dumps({"table": [{"cumulative": t[0], "name": t[1], "details": t[2]} for t in table],
                          "rolls": rolls}, indent=2))
        return 0
    total = table[-1][0]
    print(f"Encounter table ({total:g} weight):")
    for i, t in enumerate(table):
        prev = table[i - 1][0] if i else 0
        print(f"  {t[1]:<20} {(t[0] - prev) / total * 100:5.1f}%  {t[2]}")
    for p in rolls:
        print(f"Roll -> {p['name']}: {p['details']}")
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

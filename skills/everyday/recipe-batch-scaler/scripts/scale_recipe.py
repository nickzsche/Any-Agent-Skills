#!/usr/bin/env python3
"""Scale a recipe's ingredient quantities to a new yield or portion size.

Usage:
  python3 scale_recipe.py recipe.csv --servings 12 [--format md]
  python3 scale_recipe.py --self-test

CSV columns: ingredient,qty,unit,note (note optional)
Scaling is linear. Units stay as given; only qty changes.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys


def scale(rows: list[dict], factor: float) -> list[dict]:
    if factor <= 0:
        raise ValueError("factor must be > 0")
    out = []
    for r in rows:
        try:
            q = float(r["qty"])
        except ValueError:
            q = None
        out.append({"ingredient": r["ingredient"], "qty": None if q is None else round(q * factor, 3),
                    "unit": r["unit"], "note": r.get("note", "")})
    return out


def read_rows(text: str) -> list[dict]:
    rdr = csv.DictReader(io.StringIO(text))
    need = {"ingredient", "qty", "unit"}
    if not need.issubset(set(h.strip() for h in (rdr.fieldnames or []))):
        raise ValueError("CSV needs columns: ingredient,qty,unit[,note]")
    rows = [r for r in rdr if any((v or "").strip() for v in r.values())]
    if not rows:
        raise ValueError("empty input")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", help="recipe CSV (default stdin)")
    ap.add_argument("--from-servings", type=float, default=1.0)
    ap.add_argument("--servings", type=float, help="target servings (default x1)")
    ap.add_argument("--factor", type=float, help="explicit multiplier, overrides --servings")
    ap.add_argument("--format", choices=["csv", "md"], default="csv")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        text = "ingredient,qty,unit,note\nFlour,500,g,sifted\nEggs,2,ea,\nSalt,1,tsp,to taste\n"
        rows = scale(read_rows(text), 2)
        assert [r["qty"] for r in rows] == [1000, 4, 2], rows
        rows = scale(read_rows(text), 1.5)
        assert rows[1]["qty"] == 3 and rows[0]["note"] == "sifted", rows
        try:
            scale(read_rows(text), 0)
            raise AssertionError("zero factor accepted")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    try:
        f = args.factor if args.factor else (args.servings or 1) / args.from_servings
        text = open(args.file).read() if args.file else sys.stdin.read()
        rows = scale(read_rows(text), f)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"factor": f, "rows": rows}, indent=2))
        return 0
    if args.format == "md":
        print("| Ingredient | Qty | Unit | Note |")
        print("|---|---:|---|---|")
        for r in rows:
            q = "-" if r["qty"] is None else f"{r['qty']:g}"
            print(f"| {r['ingredient']} | {q} | {r['unit']} | {r['note']} |")
        return 0
    w = csv.writer(sys.stdout)
    w.writerow(["ingredient", "qty", "unit", "note"])
    for r in rows:
        w.writerow([r["ingredient"], "" if r["qty"] is None else f"{r['qty']:g}", r["unit"], r["note"]])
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

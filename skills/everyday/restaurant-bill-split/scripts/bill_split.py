#!/usr/bin/env python3
"""Split a group bill including tip and tax, per person, from an itemised list.

Usage:
  python3 bill_split.py bill.csv [--tip 10] [--tax 8] [--round]
  python3 bill_split.py --self-test

CSV columns: item,price,diners (diners = space- or '+'-separated names, or 'all')
Tip and tax are percentages of the food subtotal, shared pro-rata by spend.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys


def split(rows: list[dict], tip: float, tax: float) -> dict:
    subtotal = 0.0
    share: dict[str, float] = {}
    for r in rows:
        price = float(r["price"])
        if price < 0:
            raise ValueError(f"negative price for '{r['item']}'")
        names = [n.strip() for n in r["diners"].replace("+", " ").split() if n.strip()]
        if not names:
            raise ValueError(f"no diners for '{r['item']}'")
        subtotal += price
        for n in names:
            share[n] = share.get(n, 0) + price / len(names)
    mult = 1 + (tip + tax) / 100
    per = {n: round(v * mult, 2) for n, v in share.items()}
    return {"subtotal": round(subtotal, 2), "tip_pct": tip, "tax_pct": tax,
            "total": round(subtotal * mult, 2), "per_person": per}


def read_rows(text: str) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(text)))
    rows = [r for r in rows if any((v or "").strip() for v in r.values())]
    if not rows or not {"item", "price", "diners"}.issubset(rows[0]):
        raise ValueError("CSV needs columns: item,price,diners")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--tip", type=float, default=0.0, help="tip %% of subtotal")
    ap.add_argument("--tax", type=float, default=0.0, help="tax %% of subtotal")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        text = ("item,price,diners\nPizza,30,alice bob\nWine,20,carol\nBeer,8,alice\n")
        r = split(read_rows(text), 0, 0)
        assert r["per_person"] == {"alice": 23.0, "bob": 15.0, "carol": 20.0}, r
        r = split(read_rows(text), 10, 0)
        assert r["total"] == 63.8 and r["per_person"]["alice"] == 25.3, r
        print("self-test ok")
        return 0

    try:
        text = open(args.file).read() if args.file else sys.stdin.read()
        r = split(read_rows(text), args.tip, args.tax)
    except (ValueError, KeyError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Subtotal {r['subtotal']:.2f} + tip {r['tip_pct']:g}% + tax {r['tax_pct']:g}% = {r['total']:.2f}")
    for n, v in sorted(r["per_person"].items(), key=lambda kv: -kv[1]):
        print(f"  {n:<12}{v:.2f}")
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

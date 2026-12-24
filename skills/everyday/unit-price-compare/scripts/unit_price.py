#!/usr/bin/env python3
"""Normalise grocery unit prices (per 100 g / 100 ml / each) and rank them.

Usage:
  python3 unit_price.py basket.csv
  cat basket.csv | python3 unit_price.py --json
  python3 unit_price.py --self-test

CSV columns: name, price, qty, unit
Units: g, kg, mg, oz, lb | ml, cl, l, floz | ea, pc, pcs, unit, item
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys

UNITS = {
    "g": ("mass", 1.0), "kg": ("mass", 1000.0), "mg": ("mass", 0.001),
    "oz": ("mass", 28.3495), "lb": ("mass", 453.592),
    "ml": ("volume", 1.0), "cl": ("volume", 10.0), "l": ("volume", 1000.0),
    "floz": ("volume", 29.5735),
    "ea": ("count", 1.0), "pc": ("count", 1.0), "pcs": ("count", 1.0),
    "unit": ("count", 1.0), "item": ("count", 1.0),
}
BASIS = {"mass": 100.0, "volume": 100.0, "count": 1.0}
LABEL = {"mass": "100g", "volume": "100ml", "count": "ea"}


def normalise(name: str, price: float, qty: float, unit: str) -> dict:
    u = unit.strip().lower()
    if u not in UNITS:
        raise ValueError(f"unknown unit '{unit}' for '{name}'")
    if price < 0 or qty <= 0:
        raise ValueError(f"price must be >= 0 and qty > 0 for '{name}'")
    dim, factor = UNITS[u]
    base_qty = qty * factor
    per_basis = price / base_qty * BASIS[dim]
    return {"name": name.strip(), "price": price, "qty": qty, "unit": u,
            "dimension": dim, "per_basis": round(per_basis, 4)}


def read_rows(text: str) -> list[dict]:
    rows = list(csv.reader(io.StringIO(text)))
    rows = [r for r in rows if r and any(c.strip() for c in r)]
    if not rows:
        raise ValueError("empty input")
    if len(rows[0]) == 4 and _is_float(rows[0][1]):
        header = None
    else:
        header = [c.strip().lower() for c in rows[0]]
        rows = rows[1:]
    out = []
    for r in rows:
        if len(r) != 4:
            raise ValueError(f"expected 4 columns, got {len(r)}: {r}")
        out.append({"name": r[0], "price": r[1], "qty": r[2], "unit": r[3]})
    return out


def _is_float(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", help="CSV file (default stdin)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        p = normalise("Pasta", 1.20, 500, "g")
        assert p["dimension"] == "mass" and p["per_basis"] == 0.24, p
        kg = normalise("Flour", 2.00, 1, "kg")
        assert kg["per_basis"] == 0.2, kg
        ml = normalise("Oil", 12.99, 750, "ml")
        assert ml["per_basis"] == 1.732, ml
        ea = normalise("Bread", 2.50, 1, "ea")
        assert ea["per_basis"] == 2.5 and ea["dimension"] == "count", ea
        text = "name,price,qty,unit\nPasta,1.20,500,g\nFlour,2.00,1,kg\n"
        rows = read_rows(text)
        assert len(rows) == 2 and rows[0]["name"] == "Pasta"
        no_header = read_rows("Pasta,1.20,500,g\n")
        assert len(no_header) == 1
        try:
            normalise("X", 1, 1, "furlong")
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("unknown unit must fail")
        try:
            normalise("X", 1, 0, "g")
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("zero qty must fail")
        print("self-test ok")
        return 0

    try:
        text = (open(args.file, encoding="utf-8").read() if args.file
                else sys.stdin.read())
        rows = read_rows(text)
        items = [normalise(r["name"], float(r["price"]), float(r["qty"]), r["unit"])
                 for r in rows]
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    groups: dict[str, list[dict]] = {}
    for it in items:
        groups.setdefault(it["dimension"], []).append(it)
    cheapest = {}
    for dim, group in groups.items():
        group.sort(key=lambda x: (x["per_basis"], x["name"]))
        cheapest[dim] = group[0]

    if args.json:
        print(json.dumps({"items": items,
                          "cheapest": {d: {"name": c["name"],
                                           "per_basis": c["per_basis"],
                                           "basis": LABEL[d]}
                                       for d, c in cheapest.items()}}, indent=2))
        return 0

    for dim in ("mass", "volume", "count"):
        group = groups.get(dim)
        if not group:
            continue
        print(f"{dim.capitalize()} (per {LABEL[dim]})")
        print(f"  {'Rank':<5} {'Item':<22} {'Price':>8} {'Size':>10} {'Unit price':>11}")
        for i, it in enumerate(group, 1):
            size = f"{it['qty']:g} {it['unit']}"
            print(f"  {i:<5} {it['name'][:22]:<22} {it['price']:>8.2f} {size:>10}"
                  f" {it['per_basis']:>11.4f}")
    print("Cheapest per dimension:")
    for dim in ("mass", "volume", "count"):
        if dim in cheapest:
            c = cheapest[dim]
            print(f"  {dim}: {c['name']} at {c['per_basis']:.4f}/{LABEL[dim]}")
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

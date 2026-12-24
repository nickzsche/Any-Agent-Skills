#!/usr/bin/env python3
"""Compute loot table drop probabilities and expected pulls.

Usage:
  python3 loot_table.py table.csv [--pulls 1] [--json]
  python3 loot_table.py --self-test

CSV columns: item,weight[,value]   (weight > 0; value optional, for expected value)
Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path


def load(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = {c.strip().lower() for c in (reader.fieldnames or [])}
        if "item" not in fields or "weight" not in fields:
            raise ValueError("CSV needs columns: item,weight[,value]")
        for lineno, row in enumerate(reader, 2):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            name = row.get("item", "")
            try:
                weight = float(row.get("weight", ""))
            except ValueError as exc:
                raise ValueError(f"line {lineno}: weight must be a number") from exc
            if not name or weight <= 0:
                raise ValueError(f"line {lineno}: item required and weight > 0")
            value = None
            if row.get("value"):
                try:
                    value = float(row["value"])
                except ValueError as exc:
                    raise ValueError(f"line {lineno}: value must be a number") from exc
            rows.append({"item": name, "weight": weight, "value": value})
    if not rows:
        raise ValueError("no rows found")
    return rows


def pulls_for(prob: float, coverage: float) -> int:
    if prob <= 0:
        return 0
    if prob >= 1:
        return 1
    return math.ceil(math.log(1.0 - coverage) / math.log(1.0 - prob))


def compute(rows: list[dict], pulls: int = 1) -> dict:
    total = sum(r["weight"] for r in rows)
    items = []
    for r in rows:
        p = r["weight"] / total
        items.append({
            "item": r["item"],
            "weight": r["weight"],
            "probability": p,
            "one_in": 1.0 / p,
            "expected_per_100": p * 100.0 * pulls,
            "pulls_50": pulls_for(p, 0.5),
            "pulls_90": pulls_for(p, 0.9),
            "pulls_99": pulls_for(p, 0.99),
            "value": r["value"],
            "expected_value": p * r["value"] if r["value"] is not None else None,
        })
    items.sort(key=lambda i: (-i["probability"], i["item"]))
    total_ev = sum(i["expected_value"] for i in items if i["expected_value"] is not None)
    return {"total_weight": total, "pulls": pulls, "items": items,
            "expected_value_per_pull": total_ev if any(i["value"] is not None for i in items) else None}


def render(res: dict) -> str:
    lines = [
        f"total weight {res['total_weight']:g}",
        "item                prob     1-in     per 100   ~pulls(50/90/99)   EV",
    ]
    for i in res["items"]:
        ev = f"{i['expected_value']:.3f}" if i["expected_value"] is not None else "-"
        lines.append(
            f"{i['item']:<18} {i['probability']*100:6.2f}%  {i['one_in']:7.2f}  "
            f"{i['expected_per_100']:7.2f}   {i['pulls_50']}/{i['pulls_90']}/{i['pulls_99']}"
            f"{'':<8} {ev}"
        )
    if res["expected_value_per_pull"] is not None:
        lines.append(f"expected value per pull: {res['expected_value_per_pull']:.3f}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = [{"item": "common", "weight": 90, "value": 10.0},
            {"item": "rare", "weight": 10, "value": 100.0}]
    res = compute(rows)
    by = {i["item"]: i for i in res["items"]}
    assert abs(by["common"]["probability"] - 0.9) < 1e-9
    assert abs(by["rare"]["probability"] - 0.1) < 1e-9
    assert by["rare"]["pulls_50"] == 7  # ceil(log(0.5)/log(0.9)) = 7
    assert by["common"]["pulls_50"] == 1
    assert abs(res["expected_value_per_pull"] - 19.0) < 1e-9
    assert res["items"][0]["item"] == "common"  # sorted by probability
    res2 = compute([{"item": "only", "weight": 1, "value": None}])
    assert res2["items"][0]["probability"] == 1.0
    assert res2["items"][0]["pulls_50"] == 1
    assert res2["expected_value_per_pull"] is None
    # 2% drop: 50% chance needs 35 pulls (ceil(log .5 / log .98))
    assert pulls_for(0.02, 0.5) == 35
    assert "expected value per pull" in render(res)
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--pulls", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.csv:
        ap.print_help()
        return 2
    if args.pulls <= 0:
        print("error: --pulls must be positive", file=sys.stderr)
        return 2
    try:
        res = compute(load(Path(args.csv)), args.pulls)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(render(res))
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

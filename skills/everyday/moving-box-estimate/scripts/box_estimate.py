#!/usr/bin/env python3
"""Estimate moving boxes from an item list (volume + weight, greedy packing).

CSV columns: name,length_cm,width_cm,height_cm,weight_kg[,quantity]
Usage:
  python3 box_estimate.py items.csv [--sizes small:25,0,medium:50,0,large:90,0] [--json]
  python3 box_estimate.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import json
import math

# box type: (volume litres, max weight kg) — typical moving boxes
DEFAULT_SIZES = {
    "small": (25.0, 10.0),
    "medium": (60.0, 15.0),
    "large": (110.0, 20.0),
    "xl": (200.0, 25.0),
}


def pack(items: list[dict], sizes: dict[str, tuple[float, float]]) -> dict:
    order = sorted(sizes.items(), key=lambda kv: kv[1][0])
    boxes = []
    unpackable = []
    for it in items:
        vol = it["length"] * it["width"] * it["height"] / 1000.0  # cm^3 -> litres
        qty = it.get("quantity", 1)
        for _ in range(qty):
            if it["weight"] > max(v[1] for v in sizes.values()):
                unpackable.append({**it, "reason": "heavier than the biggest box limit"})
                continue
            placed = False
            for b in boxes:
                if b["free"] >= vol and b["weight"] + it["weight"] <= sizes[b["type"]][1]:
                    b["free"] -= vol
                    b["weight"] += it["weight"]
                    b["items"].append(it["name"])
                    b["item_count"] += 1
                    placed = True
                    break
            if placed:
                continue
            for name, (cap, maxkg) in order:
                if vol <= cap and it["weight"] <= maxkg:
                    boxes.append({
                        "type": name,
                        "free": cap - vol,
                        "weight": it["weight"],
                        "items": [it["name"]],
                        "item_count": 1,
                    })
                    placed = True
                    break
            if not placed:
                unpackable.append({**it, "reason": f"volume {vol:.1f} L exceeds every box type"})
    counts: dict[str, int] = {}
    for b in boxes:
        counts[b["type"]] = counts.get(b["type"], 0) + 1
    total_l = sum(sizes[b["type"]][0] for b in boxes)
    used_l = sum(sizes[b["type"]][0] - b["free"] for b in boxes)
    return {
        "boxes": boxes,
        "box_counts": counts,
        "total_boxes": len(boxes),
        "capacity_litres": round(total_l, 1),
        "volume_litres": round(used_l, 1),
        "fill_pct": round(100.0 * used_l / total_l, 1) if total_l else 0.0,
        "total_weight_kg": round(sum(b["weight"] for b in boxes), 1),
        "unpackable": unpackable,
    }


def parse_items(rows: list[dict]) -> list[dict]:
    items = []
    for r in rows:
        items.append({
            "name": (r.get("name") or "item").strip(),
            "length": float(r["length_cm"]),
            "width": float(r["width_cm"]),
            "height": float(r["height_cm"]),
            "weight": float(r["weight_kg"]),
            "quantity": int(r.get("quantity") or 1),
        })
    return items


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        items = parse_items([
            {"name": "books", "length_cm": "30", "width_cm": "20", "height_cm": "25", "weight_kg": "8", "quantity": "2"},
            {"name": "lamp", "length_cm": "20", "width_cm": "20", "height_cm": "40", "weight_kg": "2"},
            {"name": "fridge", "length_cm": "70", "width_cm": "70", "height_cm": "180", "weight_kg": "60"},
        ])
        res = pack(items, DEFAULT_SIZES)
        assert res["total_boxes"] == 3, res
        assert res["box_counts"] == {"small": 3}, res["box_counts"]
        assert res["unpackable"] and res["unpackable"][0]["name"] == "fridge"
        assert round(res["volume_litres"], 1) == 46.0, res
        assert sum(res["box_counts"].values()) == res["total_boxes"]
        print("self-test ok")
        return 0

    if not a.csv_path:
        ap.error("csv path is required")
    with open(a.csv_path, newline="", encoding="utf-8-sig") as fh:
        items = parse_items(list(csv.DictReader(fh)))
    res = pack(items, DEFAULT_SIZES)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Moving box estimate: {a.csv_path}")
        print(f"items packed     {sum(b['item_count'] for b in res['boxes'])}")
        for name in sorted(res["box_counts"]):
            print(f"  {name:<8} x{res['box_counts'][name]}")
        print(f"total boxes      {res['total_boxes']}")
        print(f"volume used      {res['volume_litres']:g} / {res['capacity_litres']:g} L ({res['fill_pct']:g}% fill)")
        print(f"total weight     {res['total_weight_kg']:g} kg")
        if res["unpackable"]:
            print(f"unpackable       {len(res['unpackable'])}")
            for u in res["unpackable"]:
                print(f"  - {u['name']}: {u['reason']}")
    return 1 if res["unpackable"] else 0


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

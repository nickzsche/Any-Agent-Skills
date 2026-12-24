#!/usr/bin/env python3
"""Expand a crafting recipe tree into total raw materials.

Recipe file format (JSON):
  {"planks": {"yield": 4, "ingredients": {"log": 1}},
   "stick":  {"yield": 4, "ingredients": {"planks": 1}}}

Usage:
  python3 recipe_tree.py recipes.json --item stick --count 6
  python3 recipe_tree.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def expand(item: str, count: float, recipes: dict, path: tuple = ()) -> dict[str, float]:
    if item in path:
        raise ValueError(f"recipe cycle: {' -> '.join(path + (item,))}")
    if item not in recipes:
        return {item: count}
    spec = recipes[item]
    ingredients = spec.get("ingredients")
    if not isinstance(ingredients, dict) or not ingredients:
        raise ValueError(f"recipe {item!r} has no ingredients")
    batch = spec.get("yield", 1)
    if not isinstance(batch, (int, float)) or batch <= 0:
        raise ValueError(f"recipe {item!r} has invalid yield {batch!r}")
    batches = math.ceil(count / batch)
    out: dict[str, float] = {}
    for ing, qty in ingredients.items():
        for k, v in expand(ing, qty * batches, recipes, path + (item,)).items():
            out[k] = out.get(k, 0) + v
    return out


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    recipes = {
        "planks": {"yield": 4, "ingredients": {"log": 1}},
        "stick": {"yield": 4, "ingredients": {"planks": 1}},
        "torch": {"yield": 4, "ingredients": {"stick": 1, "coal": 1}},
    }
    assert expand("stick", 6, recipes) == {"log": 1}, expand("stick", 6, recipes)
    # 6 sticks -> 2 batches -> 2 planks -> 1 batch -> 1 log
    assert expand("torch", 9, recipes)["coal"] == 3
    # 9 torches -> 3 batches -> 3 sticks -> 1 batch -> 1 plank -> 1 batch -> 1 log
    assert expand("torch", 9, recipes)["log"] == 1
    assert expand("raw_ore", 5, recipes) == {"raw_ore": 5}
    assert expand("planks", 8, recipes) == {"log": 2}
    cyc = {"a": {"ingredients": {"b": 1}}, "b": {"ingredients": {"a": 1}}}
    try:
        expand("a", 1, cyc)
    except ValueError as e:
        assert "cycle" in str(e)
    else:
        raise AssertionError("cycle accepted")
    for bad in ({"x": {"ingredients": {}}}, {"x": {"yield": 0, "ingredients": {"y": 1}}}):
        try:
            expand("x", 1, bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted bad recipe {bad}")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Expand a crafting recipe tree into raw materials.")
    ap.add_argument("path", nargs="?")
    ap.add_argument("--item")
    ap.add_argument("--count", type=float, default=1)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.path or not a.item:
        ap.error("recipe file and --item are required")
    try:
        recipes = json.loads(Path(a.path).read_text(encoding="utf-8"))
        if not isinstance(recipes, dict):
            raise ValueError("recipe file must be a JSON object")
        totals = expand(a.item, a.count, recipes)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{a.count:g} x {a.item} needs:")
    for k in sorted(totals):
        print(f"  {k:<16} {totals[k]:g}")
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

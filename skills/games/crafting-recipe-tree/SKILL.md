---
name: crafting-recipe-tree
description: Use when expanding a crafting recipe into total raw materials for N items.
---

# Crafting Recipe Tree

Expands a recursive crafting recipe (with yields per craft) into the flat list
of base materials needed for a target quantity. Handles multi-level chains
(log → planks → sticks → torches), batch ceilings (you craft whole batches),
cycles, and unknown ingredients treated as raw materials.

## When to use

- Telling a player how many logs/minutes make 9 torches in a crafting game.
- Checking whether a resource budget can satisfy a build order.
- Designing a game economy and testing recipe yields.
- Turning an in-game build guide into a shopping list.

Not for: machines with byproducts/loops that consume their own output (like
Minecraft's cobblestone loop), time/energy budgets, or recipes where "yield"
is probabilistic.

## Inputs

- A JSON file mapping item → `{"yield": n, "ingredients": {item: qty}}`.
  Omit `yield` when one craft gives one item. Items not listed are raw.
- `--item` target item, `--count` number wanted (default 1).

## Steps

1. Write the recipe JSON: every craftable item needs `ingredients`; include
   `yield` whenever one craft produces more than one.
2. Run `python3 scripts/recipe_tree.py recipes.json --item torch --count 9`.
3. The script rounds up at every batch: you cannot craft half a batch.
4. Read the base materials list; these are the quantities to gather.
5. Add intermediate items to the JSON as knowledge grows; a cycle (`a` needs
   `b`, `b` needs `a`) errors rather than recursing forever.

## Expected output

`<count> x <item> needs:` followed by one line per base material
`  <item>  <qty>` (alphabetical), quantities are totals.

## Worked example

`examples/recipes.json` has planks (4 per log), sticks (4 per plank) and
torches (4 per stick + 1 coal):

```bash
$ python3 scripts/recipe_tree.py examples/recipes.json --item torch --count 9
9 x torch needs:
  coal             3
  log              1
```

9 torches = 3 batches; 3 sticks = 1 batch → 1 plank = 1 batch → 1 log (and
3 batches of torches need 3 coal). Note the ceiling at each level: 9 is just
above 8, so you pay for a fourth torch slot in the batch.

## Failure cases

- **Repeated batch rounding**: rounding happens per level; asking for 5 torches
  gives 2 sticks, which costs 1 plank, which costs 1 log — but 2 sticks only
  needed 2 planks' worth? It's correct for whole-batch crafting; if your game
  allows sharing across crafts, recompute with your exact rules.
- **Cycle**: `a → b → a` raises `recipe cycle: a -> b -> a`, exit 1.
- **Empty ingredients** or `yield <= 0` raises ValueError with the item name.
- **Byproducts are ignored**: recipes producing a secondary output (e.g.
  crushing ore yields dust + a chance of gems) cannot be modelled; they would
  need a credit system.
- **Unknown items are raw**: a typo in an ingredient name (`plannk`) will
  silently be treated as a raw material — check your keys.
- **Fractional yields**: `yield: 0.5` works arithmetically but is odd; whole
  numbers are expected.

## Verify

```bash
python3 scripts/recipe_tree.py --self-test
```

Asserts 6 sticks cost 1 log, 9 torches cost 3 coal and 1 log, raw items pass
through, 8 planks cost 2 logs, a cycle raises ValueError, and empty
ingredients or zero yield are rejected.

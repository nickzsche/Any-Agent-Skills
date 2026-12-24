---
name: recipe-batch-scaler
description: Use when a recipe's ingredient list must be scaled to a different number of servings or batch size while keeping units and notes intact.
---

# Recipe Batch Scaler

Multiplies every ingredient quantity in a recipe CSV by a factor derived from
a target serving count (or given explicitly). Scaling is linear; units and
notes are passed through untouched. It does not convert units or adjust
seasoning, yeast or cooking times, which do not scale linearly.

## When to use

- A 4-serving recipe needs to be cooked for 12 or scaled down for 2.
- A bakery or kitchen batch sheet has to be doubled for an event.
- Producing a clean markdown ingredient table for a card or chat.

Not for: unit conversion (do that in the CSV first), or recipes where
quantities are given as ranges ("2–3 cloves") — put a single number in `qty`
and move the range to `note`.

## Inputs

CSV with columns `ingredient,qty,unit` and an optional `note`. `qty` must be
numeric for scaling; a non-numeric qty is kept as `-`. `--servings` is the
target (with `--from-servings`, default 1), or pass `--factor` directly.
`--format md` prints a markdown table, `--json` for machine output.

## Steps

1. Put the recipe in CSV, one ingredient per row, with the original serving
   count as `--from-servings`.
2. Run `python3 scripts/scale_recipe.py recipe.csv --from-servings 4 --servings 12`.
3. Round awkward results by hand (3.33 eggs → 3, plus a splash of milk).
4. Keep seasonings, yeast, salt and spices at the lower end; taste as you go.

## Expected output

A CSV (or markdown table) with the same columns and scaled quantities,
rounded to 3 decimals.

## Worked example

`examples/pancake.csv` (500 g flour, 2 eggs, 1 tsp salt) doubled:

```bash
$ python3 scripts/scale_recipe.py examples/pancake.csv --servings 2 --format md
| Ingredient | Qty | Unit | Note |
|---|---:|---|---|
| Flour | 1000 | g | sifted |
| Eggs | 4 | ea |  |
| Salt | 2 | tsp | to taste |
```

## Failure cases

- **Missing columns** exits 2; the header must contain `ingredient,qty,unit`.
- **Factor ≤ 0** (`--servings 0`) exits 2.
- **Non-numeric qty** ("a pinch") prints `-` for that row instead of scaling;
   give it a number or scale it by hand.
- **Spice and leavening**: doubling chilli or yeast rarely doubles the
   perceived intensity — scale those separately.
- **Cooking time does not scale**: a doubled batch takes longer, not twice as
   long; check with a thermometer.

## Verify

```bash
python3 scripts/scale_recipe.py --self-test
```

The self-test checks doubling the example recipe, a 1.5× scale with notes
preserved, and rejection of a zero factor.

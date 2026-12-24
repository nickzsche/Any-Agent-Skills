---
name: baker-percent-scaler
description: Use when a bread or cake recipe is written in baker's percentages and you need ingredient grams for a given flour weight, or vice versa.
---

# Baker's Percent Scaler

Converts between baker's percentages (every ingredient as a percent of total
flour weight) and grams for a chosen flour weight, and back-calculates the
percentages from a recipe's weights. It does not adjust hydration for
preferments or account for flour absorbed in a starter — fold those into the
flour and water totals first.

## When to use

- A formula lists "water 60%, salt 2%, yeast 1%" and you have 500 g of flour.
- You want to scale a recipe to exactly the flour left in the bag.
- Recording a recipe that is written in grams as percentages so it scales.

## Inputs

- Forward: `--flour-g` plus one `--pct` per non-flour ingredient (flour is
  always 100%).
- Reverse: `--from-recipe` with weights in grams, flour first.
- `--names` for readable rows (optional; defaults to item1, item2 ...).
- Optional `--json`.

## Steps

1. Total all flours (bread + whole wheat, and the flour inside a preferment)
   into one flour weight.
2. Run `python3 scripts/baker_percent.py --flour-g F --pct P1 --pct P2 ... --names ...`.
3. Weigh each ingredient; for small amounts (yeast, salt) a 0.1 g scale helps,
   otherwise round to the nearest gram.
4. To reverse-engineer a recipe, put its weights in `--from-recipe` with flour
   first and read the `%` column.

## Expected output

A table of ingredient, percent of flour and grams (or, in reverse mode, the
percentages for given weights).

## Worked example

```bash
$ python3 scripts/baker_percent.py --flour-g 500 --pct 60 --pct 2 --pct 1 --names flour water salt yeast
  ingredient  %     grams
  flour       100.0   500.0
  water        60.0   300.0
  salt          2.0    10.0
  yeast         1.0     5.0
```

60% hydration with 500 g flour gives a 300 g water dough; salt at 2% is 10 g.
Doubling the flour to 1 kg with the same percentages doubles every weight.

## Failure cases

- **Percentages that include a preferment's flour twice**: a poolish at 100%
   hydration listed as its own 20% line plus the flour also in the total makes
   the dough wetter than the formula says. Merge preferment flour and water
   into the main totals.

## Verify

`python3 scripts/baker_percent.py --self-test` prints `baker_percent: self-test passed`.

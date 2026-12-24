---
name: weighted-encounter-table
description: Use when a tabletop session needs a weighted random encounter table built from a CSV and rolled reproducibly with a seed.
---

# Weighted Encounter Table

Builds a random encounter table from CSV entries with weights, prints each
entry's effective percentage, and rolls on it. A `--seed` makes rolls
reproducible so a session log can be replayed. It rolls on one table; it does
not track time, dice damage or party state.

## When to use

- A forest hex-crawl with "60 % nothing, 30 % patrol, 10 % boss".
- A loot or weather table where weights are not percentages.
- Generating a session's pre-rolled encounters ahead of time.

Not for: nested tables, conditional modifiers or rolling damage — use a
virtual tabletop or dice tool for that.

## Inputs

CSV with columns `weight,name` and an optional `details`. Weights are any
positive numbers; they are normalised to percentages. `--roll N` rolls N
times, `--seed` fixes the random source, `--json` for machine output.

## Steps

1. List the entries with relative weights (how often each should appear).
2. Run `python3 scripts/encounter_table.py forest.csv --roll 3 --seed 42`.
3. Check the printed percentages match your intent; adjust weights if not.
4. Record the seed in your notes so the same session can be re-rolled.

## Expected output

The table with each entry's percentage, then one `Roll ->` line per roll.

## Worked example

`examples/forest.csv` (Nothing 6, Goblin patrol 3, Dragon 1):

```bash
$ python3 scripts/encounter_table.py examples/forest.csv --roll 2 --seed 42
Encounter table (10 weight):
  Nothing               60.0%  roll again next hour
  Goblin patrol         30.0%  2d4 goblins
  Dragon                10.0%  boss encounter
Roll -> Goblin patrol: 2d4 goblins
Roll -> Nothing: roll again next hour
```

## Failure cases

- **Weight ≤ 0** exits 2 naming the entry; use a small positive number for
   rare events.
- **Missing `weight` or `name` column** exits 2.
- **No seed** gives a different sequence every run — expected, but keep a
   seed if you need reproducibility.
- **Many rare entries** with weight 0.1 among weight 100 entries may never
   appear in a short session; that is the maths, not a bug.

## Verify

```bash
python3 scripts/encounter_table.py --self-test
```

The self-test rolls 200 times with seed 1 on weights 1/3/6 and checks the
weight-6 entry lands between 100 and 140 times (expected 120), and that the
same seed reproduces the same roll.

---
name: point-buy-budget
description: Use when building a D&D-style character with point buy and you need the cost of an ability array or whether it fits the budget.
---

# Point-Buy Budget

Prices an ability-score array under a point-buy system (default: the 27-point,
8–15 table used by D&D 2014) and reports whether it is legal, how many points
are left, or how far over budget it is. Cost tables can be overridden for other
systems. It does not apply racial or background bonuses, which are added after
point buy.

## When to use

- Checking a character sheet against the table's point-buy rule.
- Comparing two arrays (e.g. 15/15/14/10/8/8 vs 15/14/14/12/8/8) before a
  session.
- Answering "can I afford another 14?" mid character creation.

## Inputs

- `--score`: each ability score before racial bonuses (repeatable; usually six).
- `--budget`: total points available (default 27).
- `--cost score=points`: override a table entry (repeatable) for variants such
  as 15-point buy or a 4d4 table.
- Optional `--json`.

## Steps

1. Write down the six scores before any racial or feat bonuses.
2. Run `python3 scripts/point_buy.py --score ... --budget 27`.
3. If the build is over budget, drop scores from the cheapest column first
   (each point below 14 saves only 1–2 points; 15→14 saves 2).
4. If points remain, spend them before the game — unspent points are wasted in
   every common ruleset.
5. For a non-standard table, pass every `score=points` pair you know; entries
   not listed fall back to the default.

## Expected output

The array, its modifiers, points spent versus budget, and either the unspent
remainder or the amount over budget.

## Worked example

```bash
$ python3 scripts/point_buy.py --budget 27 --score 15 --score 15 --score 14 --score 10 --score 8 --score 8
Array:      15 15 14 10 8 8
Modifiers:  +2 +2 +2 ±0 -1 -1
Spent:      27 of 27 points
Legal build, 0 points unspent.
```

15/15/14/10/8/8 costs 9+9+7+2+0+0 = 27, exactly the budget. A 16 in any stat is
not purchasable in this system — it would be rejected as out of range.

## Failure cases

- **Scores include racial bonuses**: a half-elf's 17 already counts a +2 that
  is free; pricing it as a bought score reports ILLEGAL. Enter pre-bonus
  scores only.
- **Wrong budget**: Adventurers League uses 27, some home tables 15 or 32 —
  pass the table's number explicitly.

## Verify

`python3 scripts/point_buy.py --self-test` prints `point_buy: self-test passed`.

---
name: xp-level-curve
description: Use when a game needs an XP-per-level table or an XP-to-level lookup.
---

# XP Level Curve

Builds the total XP required at each level from a starting cost and a growth
factor, and converts a player's total XP into a level. It does not design the
content or pacing — it is the numbers table you paste into a config.

## When to use

- Setting up progression for a new RPG, idle or learning app.
- Balancing: compare two growth factors and see when the grind starts.
- Looking up what level a player with N XP has reached.

Not for: skill trees, item unlocks, or prestige resets (compute those from
the table this produces).

## Inputs

- `--max-level` number of levels including level 1.
- `--xp-first` XP needed to go from level 1 to 2.
- `--growth` multiplier applied to each subsequent step (1.0 = linear).
- `--lookup` optional total XP to convert to a level.
- Optional `--json`.

## Steps

1. Choose the first step (how long level 1 should take) and a growth factor
   (1.1–1.2 for gentle, 1.5 for steep).
2. Run the script and read the `total xp` column as the threshold for each
   level.
3. If the last level's threshold is far above what a player can reach, lower
   `--growth` or `--max-level`.
4. Copy the table into your game config; `to next` is 0 at the cap.

## Expected output

A level table with total XP and XP to the next level, plus the level for
`--lookup` when given.

## Worked example

```bash
$ python3 scripts/xp_curve.py --max-level 5 --xp-first 100 --growth 1.5 --lookup 300
XP curve  (first 100, growth 1.5)
level  total xp    to next
    1          0        100
    2        100        150
    3        250        225
    4        475        338
    5        813          -

300 total XP -> level 3
```

Each step is 1.5× the previous one. A player with 300 XP is level 3 and needs
another 175 XP to reach level 4.

## Failure cases

- **Growth 1.0** is a flat line: every level costs the same. Valid, but
  players finish fast.
- **max-level 1** raises `ValueError` — there is no step to compute.
- **xp-first 0 or negative** raises `ValueError`.
- **Rounding**: each step is rounded to an integer, so the table drifts from
  the exact geometric series at high levels.
- **Lookup above the cap** returns the max level; it does not report overflow
  XP.

## Verify

```bash
python3 scripts/xp_curve.py --self-test
```

Checks a linear curve → thresholds 0/100/200 with a 0 `to next` at the cap,
level lookups at 0, 99, 100, 150 and 999, a 1.5× curve → 0/100/250/475, and
rejection of `max-level 1`.

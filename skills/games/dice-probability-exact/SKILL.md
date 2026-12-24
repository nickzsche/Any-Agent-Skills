---
name: dice-probability-exact
description: Use when you need exact dice or random-table probabilities for game design, balance work or a rules question instead of a brute-force simulation. Computes the full probability distribution of a dice expression with rational arithmetic and reports mean, spread and tail odds.
---

# Dice Probability (exact)

Answer "what are the odds?" with an exact distribution rather than a simulation that might
be off by a percent. Sums of dice are simple convolutions, so the exact answer is cheap and
provably right — this is the lazy route once you know the math, and the trustworthy route
when a balance decision depends on it.

## When to use

- Balancing a tabletop or digital game: hit points, damage dice, save-or-suck odds.
- A rules question ("3d6+2 vs DC 12") needs a number, not a vibe.
- You want tail odds (`P(≥18)`) that a 10k-roll simulation would estimate badly.
- Checking that a dice mechanic has the mean/spread you intended.

Not for: dice pools with keep-highest / exploding dice / reroll mechanics, or card draws
without replacement. Those need their own enumeration (see Failure cases).

## Inputs

- A dice expression: `NdS` terms joined by `+`/`-`, plus flat constants.
  Examples: `d20`, `3d6+2`, `2d6+1d4-1`, `8d6`.
- Optional: thresholds to query (`--at-least 12,15`), `--json` for machine output.

## Steps

1. Get the distribution and summary statistics:

   ```bash
   python3 scripts/dice_exact.py "3d6+2"
   ```

2. Query the thresholds the game actually cares about (DC to beat, target damage):

   ```bash
   python3 scripts/dice_exact.py "3d6+2" --at-least 12,14
   ```

3. Use the numbers, not the mean alone: if `P(≥12)` is 25.9% when the design wanted "about
   a third", change the constant or the die count and re-run until the tail matches intent.
4. Sanity-check against reality before publishing a table: the distribution must sum to 1
   and `mean` must equal the sum of each die's mean (for `NdS`, `N(S+1)/2`) plus constants.

## Expected output

```
expression : 3d6+2
outcomes   : 3..20  (18 values)
mean       : 12.50
std dev    : 2.958
P(>=12)    : 0.6250  (1 in 1.6)
p5 / p50 / p95 : 8 / 12 / 17
```

With `--at-least` the tail probabilities are listed per threshold; the full table is printed
with `--table`. Exit code 0 unless the expression is invalid.

## Worked example

```bash
$ python3 scripts/dice_exact.py "2d6+1d4" --at-least 10
expression : 2d6+1d4
outcomes   : 3..16  (14 values)
mean       : 9.50
std dev    : 2.661
P(>=10)    : 0.5000  (exact 1/2)  ~1 in 2.00
p5 / p50 / p95 : 5 / 9 / 14
```

(`2d6+1d4`: minimum 3, maximum 16, 144 equally likely micro-states — exact arithmetic keeps
the fractions honest and the probability is rounded only when printed.) The distribution is
symmetric around 9.5, which is why `P(≥10)` lands on exactly one half.

## Failure cases

- **Keep-highest ("4d6 drop lowest"), exploding dice, rerolls, "roll until satisfied"**:
  these are *not* sums, so a plain convolution gives a wrong answer. The script refuses
  such syntax with an explicit error instead of silently computing the naive sum.
- **Dice pools counted as successes** (Shadowrun/World of Darkness style) are binomial, not
  sums — use a binomial calculation, not this script.
- **Huge expressions** (e.g. `1000d1000`) are computable but the printed table is useless;
  use `--json` or `--at-least` only, and expect Fractions to be slower than you'd like.
- Negative or zero-sided dice (`0d6`, `2d0`) are rejected — they are almost always a typo.
- **Non-transitive dice** cannot be judged from one expression: compare two expressions with
  the same `--at-least` thresholds, or enumerate both distributions.

## Verify

```bash
python3 scripts/dice_exact.py --self-test
```

Asserts `2d6` has 11 outcomes with `P(7) = 6/36`, `mean = 7`, `P(≥10) = 1/6`; `d20` is
uniform at 1/20; every printed distribution sums to exactly 1; and rejected syntax raises.

---
name: coffee-brew-ratio
description: Use when scaling a coffee recipe to a target yield or checking its brew ratio.
---

# Coffee Brew Ratio

Scales a brew recipe to the number of cups wanted, or from a fixed coffee
dose, using per-method water-to-coffee ratios. It does not model grind size,
water temperature or extraction time — those are technique, this is the
arithmetic for the scale.

## When to use

- Brewing for guests and the recipe is written for one cup.
- You have 18 g of coffee and want to know how much water to pour.
- Comparing how strong a French press is against a pour-over.

Not for: espresso pressure/flow profiling, cold-brew concentrate dilution, or
bean freshness.

## Inputs

- `--method` `espresso`, `pour-over`, `french-press`, `cold-brew` or `moka-pot`.
- `--cups` number of cups (ignored when `--dose-g` is given).
- `--cup-ml` cup size; defaults per method (250 ml, 40 ml for espresso).
- `--ratio` water:coffee as `1:16` or just `16`.
- `--dose-g` scale from a fixed coffee dose instead of cups.
- Optional `--json`.

## Steps

1. Pick the method; the default ratio is the common one for it.
2. Run with `--cups` for a batch or `--dose-g` when the coffee is pre-weighed.
3. Weigh water in grams (1 ml ≈ 1 g) and coffee to 0.1 g.
4. Taste; adjust the ratio by ±1 (more water = weaker) rather than changing
   grind first.

## Expected output

Coffee and water in grams, the ratio, equivalent cups and a strength
indicator (dissolved-solids percentage).

## Worked example

```bash
$ python3 scripts/brew_ratio.py --method pour-over --cups 2
Brew recipe: pour-over
coffee           31.2 g
water            500 g
ratio            1:16
cups             2
dissolved solids ~6.25% (strength indicator)
```

Two 250 ml cups of pour-over at 1:16 need 31.2 g of coffee and 500 g of
water. For espresso, a 1:2 ratio with an 18 g dose gives 36 g of yield.

## Failure cases

- **Ratio given as coffee:water** (e.g. `1:16` meaning 1 g coffee per 16 g
  water) is parsed as 16; writing `16:1` gives 1/16 and a 16× too-strong
  brew. Check the printed `ratio` line.
- **`--dose-g` with a non-positive value** raises `ValueError`.
- **Cup size default differs per method**: an espresso "cup" is 40 ml, a
  pour-over cup 250 ml. Always set `--cup-ml` when comparing methods.
- **Strength indicator** assumes full extraction; real yield is 18–22 %, so
  treat the percentage as a relative scale only.

## Verify

```bash
python3 scripts/brew_ratio.py --self-test
```

Checks `1:16` and `15` ratio parsing, a two-cup pour-over → 500 g water /
31.2 g coffee, an 18 g espresso dose → 36 g yield, a 350 ml French press →
25 g coffee, and rejection of zero cups.

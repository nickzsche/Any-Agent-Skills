---
name: break-even-calculator
description: Use when a product or service needs its break-even point, contribution margin or margin of safety from fixed costs, price and variable cost. Computes units and revenue to break even and the profit at an expected volume.
---

# Break-Even Calculator

Break-even is fixed costs divided by contribution margin, but most people then forget
the whole-unit ceiling, revenue at break-even, and how far expected sales sit above
the line. This computes all of them from three numbers, with checks on the inputs.

## When to use

- Pricing a product or service and checking how many sales cover fixed costs.
- Writing or reviewing an investor/bank projection.
- Comparing two price points or two variable-cost scenarios.
- Deciding whether a side project's expected volume clears its fixed costs.
- Sanity-checking someone else's break-even claim.

Not for: multi-product mixes with different margins (compute each separately or use
weighted contribution), time-varying/seasonal cash flow, or financing costs/taxes.

## Inputs

- `--fixed`: fixed costs for the period (rent, salaries, tools, licenses) in currency.
- `--price`: selling price per unit.
- `--variable`: variable cost per unit (materials, payment fees, packaging).
- Optional `--expected`: expected sales volume for the same period.
- `--currency` label (default TRY, cosmetic only).

## Steps

1. **Put all costs on the same period** (month or year) and the same currency. The
   result is per that period.
2. **Run the calculator**:

   ```bash
   python3 scripts/break_even.py --fixed 50000 --price 120 --variable 45 --expected 900
   ```

3. **Interpret**:
   - Contribution margin per unit (`price − variable`) must be positive or the business
     loses money on every sale (script exits 2).
   - Break-even units: sell more than `ceil(units)` to profit. The script shows both the
     exact value and the whole-unit ceiling.
   - Break-even revenue: `exact units × price`; useful for a target chart.
   - Margin of safety: `(expected − break-even) / expected`; below ~20% is thin, below
     zero is a loss.
4. **Stress-test** with three quick runs: change price by ±10%, variable cost by +10%,
   and fixed costs by ±10%; see which moves break-even most — that's the lever to manage.
5. **Check the fixed-cost list** — the most common error is missing subscriptions,
   card fees or your own time.

## Expected output

```
Contribution margin per unit: 75.00 TRY
Contribution margin ratio:    62.5%
Break-even units:             666.67 (sell 667 whole units)
Break-even revenue:           80,000.00 TRY
At 900 units: profit 17,500.00 TRY, margin of safety 25.9%
```

Exit status: 0 on success, 2 when inputs are invalid (price ≤ variable cost, negative
fixed cost, missing arguments).

## Worked example

Fixed costs 50,000, price 120, variable cost 45, expected 900 units a month:

```bash
$ python3 scripts/break_even.py --fixed 50000 --price 120 --variable 45 --expected 900
Contribution margin per unit: 75.00 TRY
Contribution margin ratio:    62.5%
Break-even units:             666.67 (sell 667 whole units)
Break-even revenue:           80,000.00 TRY
At 900 units: profit 17,500.00 TRY, margin of safety 25.9%
```

You must sell 667 units (80,000 TRY revenue) to cover fixed costs; at 900 units you
make 17,500 TRY with a 25.9% cushion. Raising price to 130 with the same costs lifts
contribution to 85 and cuts break-even to ~589 units — run it to compare.

## Failure cases

- **Price ≤ variable cost**: no volume can break even; the script exits 2. Fix pricing
  or cost structure before anything else.
- **Mixed periods**: monthly rent with annual salary as "fixed" understates break-even
  by 12×. Convert everything to the same period first.
- **Per-unit vs total costs**: putting total variable costs in `--variable` divides
  wrong by the volume. Pass per-unit variable cost.
- **Whole-unit rounding**: `666.67 → 667` units; if units are not discrete (e.g.
  hours, kg), the exact value is the real break-even.
- **Multi-product**: this assumes one product with one margin. Weighted-average
  contribution or per-product calculations are needed for a mix.
- **Ignoring taxes, financing and owner salary**: add them to fixed costs for a cash
  view if they are real costs in the period.

## Verify

```bash
python3 scripts/break_even.py --self-test
```

Asserts contribution 75, margin ratio 62.5%, break-even 666.67 (ceil 667), revenue
80,000, profit 17,500 at 900 units, positive margin of safety, negative profit below
break-even, and that zero contribution and negative fixed costs raise.

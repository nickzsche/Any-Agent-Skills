---
name: depreciation-schedule
description: Use when an asset needs a year-by-year depreciation schedule and book value under straight-line or declining balance.
---

# Depreciation Schedule

Builds a year-by-year depreciation table for a single asset under straight-line
and/or declining-balance (double-declining by default, switching to
straight-line when that yields a larger deduction). It is a book schedule for a
single asset; it does not handle tax conventions like half-year or MACRS, asset
disposals mid-year, or impairment.

## When to use

- A small business or finance plan needs monthly/annual depreciation entries
  and closing book values for a capital asset.
- Comparing straight-line vs accelerated depreciation for cash-flow timing.
- Checking a spreadsheet's depreciation column against an independent method.
- Preparing a fixed-asset register entry with a salvage value and useful life.

Not for: tax-filing schedules (MACRS, Section 179, bonus depreciation), group
or component depreciation, or partial-year conventions. Those change the
numbers materially; use your jurisdiction's rules.

## Inputs

- Asset cost (`--cost`), salvage value (`--salvage`), useful life in years
  (`--life`).
- Method: `both` (default), `straight-line`, or `declining`.
- Optional `--factor` for declining balance (2 = double declining, 1.5 = 150%
  declining).

## Steps

1. Enter cost, salvage and life. Salvage must be between 0 and cost.
2. Run with the default `both` to see the two schedules side by side.
3. Straight-line spreads `(cost - salvage) / life` evenly; the final year takes
   any rounding residual so the closing value lands exactly on salvage.
4. Declining balance applies `opening × factor / life` each year, but never
   depreciates below salvage and switches to straight-line when straight-line
   over the remaining life exceeds the declining charge.
5. Use `--json` to feed the rows into a ledger or spreadsheet; totals always
   equal `cost - salvage`.

## Expected output

Header with cost/salvage/life, then one table per method: `Year  Opening
Depreciation  Closing` and a `Total depreciation` line. JSON output nests the
rows under `schedules["straight-line"]` and `schedules["declining"]`.

## Worked example

A 12,000 asset with 2,000 salvage and a 5-year life:

```bash
$ python3 scripts/depreciation.py --cost 12000 --salvage 2000 --life 5
Depreciation schedule: cost 12000.00, salvage 2000.00, life 5 years

Straight-line
Year  Opening   Depreciation  Closing
1      12000.00       2000.00  10000.00
2      10000.00       2000.00   8000.00
3       8000.00       2000.00   6000.00
4       6000.00       2000.00   4000.00
5       4000.00       2000.00   2000.00
Total depreciation 10000.00

Declining balance (2x, switch to straight-line)
Year  Opening   Depreciation  Closing
1      12000.00       4800.00   7200.00
2       7200.00       2880.00   4320.00
3       4320.00       1728.00   2592.00
4       2592.00        592.00   2000.00
5       2000.00          0.00   2000.00
Total depreciation 10000.00
```

Both methods depreciate exactly 10,000 in total; accelerated front-loads it,
and the declining schedule's fourth year is capped at the remaining
depreciable amount so closing never falls below salvage.

## Failure cases

- **Salvage greater than cost, negative values, or life < 1** exit 2 with a
  message.
- **Mid-year acquisition**: the schedule assumes a full first year. For a
  half-year convention, run the schedule then halve the first and last years,
  or use the tax rule directly.
- **Zero salvage and declining balance**: the final year's closing value can be
  a small residual, but the last-year logic forces it to salvage (0), so the
  total still ties out.
- **`factor` other than 2** gives 150% etc. but the switch-to-straight-line
  logic still applies; the printed label shows the factor used.
- **Rounding**: each row is rounded to cents and the last year plugs the
  difference; a spreadsheet that rounds each year differently may differ by a
  few cents.

## Verify

```bash
python3 scripts/depreciation.py --self-test
```

The self-test checks the straight-line rows, the declining rows
(4800/2880/1728/592/0), that closing never drops below salvage, that total
depreciation equals cost minus salvage, and that invalid inputs are rejected.

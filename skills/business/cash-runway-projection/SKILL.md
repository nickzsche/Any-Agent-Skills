---
name: cash-runway-projection
description: Use when you know today's cash balance and monthly burn and need the month the balance hits zero, including a growing or shrinking burn.
---

# Cash Runway Projection

Projects a bank balance month by month from a starting balance, a net monthly
burn and an optional monthly burn growth rate, and reports the month the
balance reaches zero. It is a straight-line-plus-growth model; it does not
forecast revenue, financing or seasonality.

## When to use

- "With 50k in the bank and 4k/month burn, when do we run out?"
- Showing a founder what a 3% monthly burn growth does to the deadline.
- Comparing a hire (burn +1500) against the current runway.

Not for: a real financial model with revenue, payment terms or funding
rounds — use a spreadsheet for that.

## Inputs

- `--balance`: cash on hand today, in any currency (positive).
- `--burn`: net cash leaving per month; positive = losing money.
- `--growth`: fractional monthly change in burn (0.03 = burn grows 3 % per
  month, -0.10 = shrinking). Default 0.
- `--months`: horizon to project, default 36.
- `--json` for the full schedule plus `runway_months`.

## Steps

1. Take the balance from the bank and burn from last month's cash-flow
   statement (money out minus money in).
2. Run `python3 scripts/runway.py --balance 50000 --burn 4000`.
3. Add `--growth` if burn is trending (hiring, price rises).
4. Read the final `Runway:` line; the table shows the balance at each month
   end for a chart.

## Expected output

A table of month, burn and end balance, then a `Runway: N months` line (or
`> N months` when cash survives the horizon). Fractional months come from
linear interpolation between the last positive and first negative balance.

## Worked example

```bash
$ python3 scripts/runway.py --balance 10000 --burn 2500 | tail -1
Runway: 4.0 months
```

10000 / 2500 = exactly 4 months. With `--balance 50000 --burn 4000 --growth 0.03`
the burn climbs from 4000 to 5376 by month 11 and the balance turns negative
in month 11, giving `Runway: 10.8 months` instead of the flat 12.5.

## Failure cases

- **Balance ≤ 0 or months < 1** exits 2.
- **Burn ≤ 0** (profitable) never hits zero: the output says `> N months`;
   that is the answer, not a bug.
- **Growth ≤ -1** makes burn negative after one month — nonsense input; clamp
   growth to a realistic range.
- **Negative burn growth with low burn** can flip the sign and project infinite
   runway; treat any growth below -0.5 as suspect.
- **Timing**: the model spends at the start of the month; real payroll dates
   shift the result by up to a month.

## Verify

```bash
python3 scripts/runway.py --self-test
```

The self-test checks the exact 4-month case, that growth shortens runway,
and that a tiny burn reports no zero crossing within the horizon.

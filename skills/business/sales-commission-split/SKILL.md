---
name: sales-commission-split
description: Use when a deal's commission pool must be split across several people.
---

# Sales Commission Split

Splits a deal's commission pool across contributors by percentage, after
recovering a draw taken as an advance. It does not calculate tiered or
accelerated rates, taxes, or clawbacks from earlier periods — give it a flat
rate and a split list and it returns the cheque amounts.

## When to use

- An account executive, sales engineer and customer success share one deal.
- A rep on a draw needs the advance subtracted before the split.
- Auditing a payout statement against the agreed percentages.

Not for: multi-tier accelerators (compute the pool with your tier table
first, then split), bonuses, or payroll withholding.

## Inputs

- `--deal` the booked amount in any currency.
- `--rate` the commission rate as a decimal (`0.10` = 10 %).
- `--splits` comma-separated `NAME:PERCENT` pairs that must sum to 100.
- `--draw` optional recoverable advance removed from the pool first.
- Optional `--json`.

## Steps

1. Compute the gross pool: deal × rate.
2. Subtract the draw (never below zero) to get the net pool.
3. Apply each person's percentage to the net pool; each share is rounded to
   cents independently.
4. Check `distributed` plus `rounding left` equals the net pool.
5. Use `--json` to feed payroll or a spreadsheet.

## Expected output

Deal, gross pool, draw recovered, net pool, one line per person with
percentage and amount, and the distributed total.

## Worked example

```bash
$ python3 scripts/commission_split.py --deal 24000 --rate 0.10 --splits AE:60,SE:25,CS:15 --draw 400
Commission split
deal              24000.00
gross pool        2400.00
draw recovered    400.00
net pool          2000.00
  AE                60.0%     1200.00
  SE                25.0%      500.00
  CS                15.0%      300.00
distributed       2000.00
```

A $24 000 deal at 10 % yields a $2400 pool. The rep already drew $400, so
$2000 is split 60/25/15.

## Failure cases

- **Percentages not summing to 100** raises `ValueError` naming the actual
  total — a 60/30 split is rejected.
- **Draw larger than the pool** yields a zero net pool and zero shares; the
  unpaid draw balance is not carried forward here.
- **Negative deal or rate** raises `ValueError`.
- **Rounding**: with three or more shares the cent-rounded amounts can differ
  from the pool by a cent; `remainder` reports it.
- **Malformed split** (`AE:60,SE`, `garbage`) raises `ValueError`.

## Verify

```bash
python3 scripts/commission_split.py --self-test
```

Checks a 60/25/15 split of a $2400 pool → 1440/600/360, the same split after
a $400 draw → 1200/500/300, a draw exceeding the pool → zero, and rejection
of splits that do not sum to 100.

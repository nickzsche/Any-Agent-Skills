---
name: proration-refund-calc
description: Use when a subscription refund or mid-cycle price change needs day-by-day proration.
---

# Proration Refund Calc

Computes a mid-cycle refund or the charge/credit from changing a subscription
price, prorating by actual calendar days in the billing period. It does not read
billing systems, apply taxes, or handle plan-feature proration (seat counts,
usage tiers) — it is the arithmetic you put in the credit memo.

## When to use

- A customer cancels halfway through a monthly plan and asks for a refund.
- Upgrading a plan mid-cycle: what is the charge for the remaining days.
- Downgrading mid-cycle: what credit is due.
- Auditing a billing system's proration line against a manual calculation.

Not for: tax or VAT adjustments (apply after), annual plans billed monthly
(split the cycle first), or usage-based charges. Rounding per line may differ
from a system that rounds in minor units per day.

## Inputs

- `--price` current cycle price.
- `--cycle-start` and `--cycle-end` as `YYYY-MM-DD`; the end date is exclusive
  (01-01 to 01-31 is 30 days).
- `--change-date` inside the cycle; days before it are "used".
- `--mode refund` (default) for cancellation refunds, `charge` for a price
  change.
- `--new-price` with `charge` mode: the new cycle price (defaults to the old
  price, giving 0).
- Optional `--json`.

## Steps

1. Confirm the billing period length: with inclusive monthly billing, a
   Jan 1–Jan 31 cycle entered as `--cycle-start 2026-01-01 --cycle-end
   2026-01-31` is 30 days; if your system treats Jan 31 as the last day
   inclusive, add one day to the end date.
2. Run `--mode refund` for a cancellation; the amount is remaining days ×
   (price ÷ cycle days).
3. Run `--mode charge --new-price N` for a plan change; a positive amount is a
   charge, a negative amount is a credit (reported as `kind credit`).
4. Put the printed breakdown into the invoice or credit memo.
5. Use `--json` to feed a billing script or spreadsheet.

## Expected output

Cycle length, used days, remaining days, daily rate, one or two value lines,
and the final amount with its kind (`refund`, `charge`, or `credit`). `--json`
returns those fields plus the `lines` array.

## Worked example

```bash
$ python3 scripts/proration.py --price 30 --cycle-start 2026-01-01 \
    --cycle-end 2026-01-31 --change-date 2026-01-11 --mode refund
Proration
cycle            2026-01-01 .. 2026-01-31 (30 days)
used             10 days
remaining        20 days
daily rate       1.0000
unused days refunded                20d       20.00
refund                                        20.00
```

A $30 plan cancelled after 10 of 30 days refunds $20 for the 20 unused days.

## Failure cases

- **Change date outside the cycle** raises `ValueError` (before start, after
  end, or used > total).
- **Cycle end before start** raises `ValueError`.
- **30/31-day months**: a Jan 1–Feb 1 cycle is 31 days, a Mar 1–Apr 1 cycle is
  31, February is 28/29. The daily rate differs by month; do not assume 30.
- **Rounding**: each line is rounded to cents independently, so a split refund
  plus a retained amount can differ by a cent from the original price. Check
  totals against the invoice.
- **Tax already charged** is not reversed here: refunds usually return tax paid
  too — add it from the original invoice.
- **Charge with no `--new-price`** yields 0.00 (`kind charge`); pass the new
  price explicitly.

## Verify

```bash
python3 scripts/proration.py --self-test
```

The self-test checks the 10/20-day split on a $30/30-day cycle → $20 refund,
a $30→$60 upgrade → $20 charge, a $30→$15 downgrade with 6 remaining days → $3
credit, a 31-day cycle refunding the full price, and rejection of an out-of-range
change date.

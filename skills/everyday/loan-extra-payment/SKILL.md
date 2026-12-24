---
name: loan-extra-payment
description: Use when deciding whether paying extra each month on a loan is worth it and how much it saves.
---

# Loan Extra Payment

Compares a fixed-rate loan paid as scheduled against paying the same amount
plus a fixed extra every month. Reports months and interest saved. Ignores
prepayment penalties, fees, taxes and variable rates.

## When to use

- "Should I pay an extra 200 a month on the mortgage or invest it?"
  (gives the loan side of the comparison; compare with the after-tax
  investment return).
- Checking a lender's payoff quote.

## Inputs

- `--principal` remaining balance.
- `--apr` annual rate in percent (nominal, not effective).
- `--months` remaining term in months.
- `--extra` extra paid every month (default 0).
- Optional `--json`.

## Steps

1. Take the remaining balance and remaining term from the latest statement,
   not the original loan.
2. Run `python3 scripts/loan_payoff.py`.
3. Compare interest saved against what the extra payment would earn after tax
   elsewhere; paying off a 6 % loan is a guaranteed 6 % return.
4. Confirm the lender applies the extra to principal and has no prepayment fee.

## Expected output

Scheduled monthly payment, months and interest for both scenarios, and the
savings.

## Worked example

```bash
$ python3 scripts/loan_payoff.py --principal 200000 --apr 6 --months 360 --extra 200
loan 200,000 at 6 % for 360 months, extra 200/month
monthly payment   1,199.10
base              360 months, interest 231,676
with extra        252 months (21.0 yrs), interest 151,876
saved             108 months (9.0 yrs), 79,801 interest
```

200 extra a month on a 200k / 6 % / 30-year mortgage cuts 9.0 years and about
79.8k of interest.

## Failure cases

- **Variable-rate loan**: the amortization assumes the rate never changes;
   re-run with the current rate and treat it as an estimate.
- **Extra payment not applied to principal**: some servicers hold it as a
   prepayment of next month's bill; the schedule then looks like base.

## Verify

`python3 scripts/loan_payoff.py --self-test` prints `self-test ok`.

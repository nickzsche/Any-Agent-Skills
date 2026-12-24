---
name: freelance-quote-builder
description: Use when turning estimated hours and a rate into a client quote with expenses, margin, discount and tax.
---

# Freelance Quote Builder

Builds a quote line by line: hours × rate + expenses, then margin, discount and
tax in that order. It is arithmetic only — it does not choose the rate.

## When to use

- Pricing a fixed-scope project from an hours estimate.
- Checking a handwritten quote for ordering mistakes (tax before discount
  inflates the total).

## Inputs

- `--hours` and `--rate`.
- `--expenses` pass-through costs (travel, licences, hosting).
- `--margin-pct` buffer for scope creep, applied on labour + expenses.
- `--discount-pct` applied on the subtotal after margin.
- `--tax-pct` applied on the discounted subtotal.
- Optional `--json`.

## Steps

1. Estimate hours per task, add ~15 % for communication and revisions.
2. Add pass-through expenses at cost.
3. Decide margin (10–20 % typical) and any discount.
4. Run `python3 scripts/quote.py`.
5. Quote the total; keep the effective rate (total before tax ÷ hours) as your
   sanity check against past projects.

## Expected output

Line items and the total, plus the effective hourly rate before tax.

## Worked example

```bash
$ python3 scripts/quote.py --hours 10 --rate 100 --expenses 250 --margin-pct 15 --tax-pct 20 --discount-pct 10
hours x rate      10 x 100.00 = 1,000.00
expenses          250.00
margin 15 %       187.50
subtotal          1,437.50
discount 10 %     143.75
tax 20 %           258.75
total             1,552.50
```

10 hours at 100 plus 250 expenses, 15 % margin, 10 % discount and 20 % tax
quotes at 1,552.50 — an effective 129.38 per hour before tax.

## Failure cases

- **Tax computed before discount** overcharges by tax × discount (here 28.75).
  Discount is always applied first.
- **Forgetting expenses in the margin base**: margin on labour only under-prices
  pass-through cost overruns; the script applies it on labour + expenses.

## Verify

`python3 scripts/quote.py --self-test` prints `self-test ok`.

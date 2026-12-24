---
name: customer-lifetime-value
description: Use when you have average order value, purchase frequency, margin and churn and need a customer lifetime value plus a CLV to acquisition-cost ratio and payback period.
---

# Customer Lifetime Value

Computes a simple CLV from average order value, orders per year, gross margin and annual churn,
optionally discounted and compared against acquisition cost. Prints the annual contribution,
expected lifetime, CLV, and the CLV:CAC ratio with a warning under 3.

## When to use

- Deciding how much to spend to acquire a customer for a subscription or repeat-purchase business.
- Comparing two customer segments by value rather than revenue.
- Sanity-checking a marketing budget before committing it.

Not for: cohort-based or predictive CLV (use a regression on real purchase data), one-off
purchases with no repeat behaviour, or accounting revenue recognition.

## Inputs

- `--aov`: average order value.
- `--orders-per-year`: orders per customer per year.
- `--margin`: gross margin as a fraction, for example `0.3`.
- `--churn`: annual churn rate as a fraction, for example `0.25`.
- `--discount`: annual discount rate, optional, default 0.
- `--cac`: customer acquisition cost, optional.

## Steps

1. **Pull** AOV, order frequency, margin and churn from your billing or analytics system.
2. **Run**:

   ```bash
   python3 scripts/clv_calc.py --aov 60 --orders-per-year 4 --margin 0.3 --churn 0.25 --cac 72
   ```

3. **Compare** CLV:CAC to 3; below that, lower acquisition cost or churn before spending more.

## Expected output

```
Annual contribution per customer: 72.00
Expected customer lifetime: 4.00 years
CLV: 288.00
CAC: 72.00  CLV:CAC = 4.0  payback 365 days
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/clv_calc.py --aov 60 --orders-per-year 4 --margin 0.3 --churn 0.25 --cac 72
Annual contribution per customer: 72.00
Expected customer lifetime: 4.00 years
CLV: 288.00
CAC: 72.00  CLV:CAC = 4.0  payback 365 days
$ echo $?
0
```

A customer pays back their acquisition cost in exactly one year and is worth four times it.
Adding `--discount 0.1` lowers the lifetime to 3.14 years and the CLV to 226.29, since future
years count for less.

## Failure cases

- **Churn above 100%**: `--churn 1.5` → exit 2; annual churn cannot exceed 1.
- **Zero churn**: `--churn 0` → exit 2; a customer who never leaves has infinite value, so
  model a small churn instead.
- **Margin as a percentage**: `--margin 30` is treated as 3000% and gives an absurd CLV; pass
  `0.3`.
- **Seasonal businesses**: a single annual churn figure hides cohort timing; segment first.

## Verify

```bash
python3 scripts/clv_calc.py --self-test
```

Asserts the worked example, the discounted variant, the CAC ratio and payback, and rejection
of invalid inputs including negative CAC.

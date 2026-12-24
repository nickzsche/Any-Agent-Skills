---
name: car-keep-or-replace
description: Use when a repair quote must be compared against buying a newer car over a fixed number of years.
---

# Car Keep or Replace

Compares keeping the current car (repair plus fuel, minus what it is still worth)
against replacing it (purchase minus resale of the old car, plus fuel). It does
not include insurance, tax, maintenance or financing — add them to the relevant
costs if they differ materially.

## When to use

- A mechanic quotes a big repair and the car is worth less than the quote.
- Deciding between a fuel-hungry car and a cheaper-to-run replacement.
- Checking whether a repair pays for itself within the years you plan to keep it.

Not for: lease-vs-buy analysis or resale-value forecasting.

## Inputs

- `--repair` one-off repair cost for the old car.
- `--annual-fuel-old` yearly fuel cost of the current car.
- `--annual-fuel-new` yearly fuel cost of the replacement.
- `--new-price` price of the replacement car.
- `--old-resale` what a dealer/private buyer pays for the current car today.
- `--years` horizon in years.
- `--old-remaining-value` what the old car is worth after the horizon, default 0.

## Steps

1. Get the repair quote and the old car's resale value.
2. Estimate yearly fuel for both cars (km per year × consumption × price).
3. Pick the horizon — the years you would keep either car.
4. Run the script; the last line names the cheaper option and the margin.

## Expected output

`keep` cost, `replace` cost, and the cheaper option with the absolute difference.

## Worked example

```bash
$ python3 scripts/keep_or_replace.py --repair 2400 --annual-fuel-old 2200 --annual-fuel-new 1500 --new-price 18000 --old-resale 4000 --years 3 --old-remaining-value 1000
keep:    8000.0
replace: 18500.0
keep is cheaper by 10500.0
```

Keeping costs 2400 + 3×2200 − 1000 = 8000; replacing costs 18000 − 4000 +
3×1500 = 18 500. The repair is clearly worth it over three years.

## Failure cases

- **`--years 0`** raises `ValueError`; the comparison would be meaningless.
- **Missing any required flag** exits with a usage message listing them.
- **Ignoring insurance and maintenance** can flip the result for luxury or
  ageing cars; add those to fuel if they differ.
- **Resale optimism** on the old car shrinks the replace cost — use a real
  offer, not a listing price.

## Verify

```bash
python3 scripts/keep_or_replace.py --self-test
```

Checks the worked example, a case where replacing wins, and rejection of a
zero-year horizon.

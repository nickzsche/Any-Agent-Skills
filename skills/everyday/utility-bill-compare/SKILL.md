---
name: utility-bill-compare
description: Use when comparing utility bills across periods and you need usage per day, unit price and which jumps are real rather than billing-day noise.
---

# Utility Bill Compare

Utility bills cover 28 to 35 days, so raw usage can drop while daily consumption is
flat. This compares consecutive periods on a per-day basis, computes unit price
(cost ÷ usage), and flags periods where daily usage or total cost moved more than a
threshold (default 20%).

## When to use

- Checking whether a spike in the electricity, gas or water bill is real.
- Comparing a 28-day February bill with a 31-day January bill fairly.
- Spotting a tariff or unit-price increase independent of consumption.
- Building evidence for a billing dispute or landlord conversation.
- Reviewing a year of bills for an unexpected trend.

Not for: projecting future bills from weather data, splitting a shared bill across
tenants, or integrating smart-meter interval data (use the CSV rows as periods).

## Inputs

- CSV with columns: `period_start`, `period_end` (YYYY-MM-DD, inclusive), `usage`
  (kWh, m³ or therms — any consistent unit), `cost`.
- Optional `--threshold N` — percent change that triggers a flag (default 20).

## Steps

1. **Export the bills**: one row per billing period, inclusive start and end dates,
   numeric usage and cost, no currency symbols. Copy the exact meter units (do not mix
   kWh and MWh).
2. **Run the comparison**:

   ```bash
   python3 scripts/utility_bill_compare.py bills.csv
   ```

3. **Read the table**:
   - `days` — inclusive period length; check for estimated-meter periods.
   - `usage/day` — the fair number for comparing periods of different lengths.
   - `unit` — `cost ÷ usage`; a jump here means a tariff change, not usage.
   - `change` — percent change vs the previous row in daily usage and total cost;
     `FLAG(...)` names which one crossed the threshold.
4. **Investigate flagged periods**: compare `usage/day` (consumption) with `unit`
   (price). Usage up + unit flat = weather/appliance/leak. Units up + usage flat =
   tariff, fee or meter-read issue.
5. **Re-run with a different `--threshold`** (e.g. `--threshold 10`) to see smaller
   drifts, or drop the flag noise with `--threshold 50`.

## Expected output

```
period                   days    usage usage/day       cost     unit  change
2026-01-01..2026-01-31     31    310.0     10.00    1240.00   4.0000  baseline
2026-02-01..2026-02-28     28    280.0     10.00    1150.00   4.1071  usage +0.0%  cost -7.3%
2026-03-01..2026-03-31     31    405.0     13.06    1710.00   4.2222  usage +30.6%  cost +48.7%  FLAG(usage+cost)
3 period(s), 1 over the 20% threshold
```

Exit status: 0 on success (flags are informational), 2 on unreadable files, bad dates,
negative usage/cost or `period_end` before `period_start`.

## Worked example

`examples/bills.csv` has January, February and March 2026 bills:

```bash
$ python3 scripts/utility_bill_compare.py examples/bills.csv
period                   days    usage usage/day       cost     unit  change
2026-01-01..2026-01-31     31    310.0     10.00    1240.00   4.0000  baseline
2026-02-01..2026-02-28     28    280.0     10.00    1150.00   4.1071  usage +0.0%  cost -7.3%
2026-03-01..2026-03-31     31    405.0     13.06    1710.00   4.2222  usage +30.6%  cost +48.7%  FLAG(usage+cost)
3 period(s), 1 over the 20% threshold
```

February's raw usage fell 9.7%, but over 28 days it is exactly 10.00/day — no flag.
March is 30.6% more per day with the unit price up only 2.8%, so most of the bill
increase is consumption (heating or a new appliance), not a tariff change.

## Failure cases

- **Metered vs estimated reads**: estimated bills repeat usage or assign it to the
  wrong period; look for `estimated` on the bill before trusting a flag.
- **Mixed units** (kWh vs MWh, m³ vs CCF) look like 1000× spikes; convert first.
- **Inclusive dates**: `period_start=2026-01-01`, `period_end=2026-01-31` counts 31
  days; if your bill gives exclusive end dates, subtract a day.
- **Seasonal weather** drives real usage swings; a 30% winter jump is not fraud.
- **Partial-period moves/credits** show as tiny `days`; the per-day math still works
  but the period is not comparable.
- **Taxes and fees** included in `cost` raise the unit price without consumption
  changing — check a bill detail if `unit` jumps.
- **Negative or zero usage** (credit rows) exits 2; remove credit lines first.

## Verify

```bash
python3 scripts/utility_bill_compare.py --self-test
```

Asserts inclusive day counts (31/28/31), usage-per-day and unit price, Feb flat daily
usage despite lower total, March flag `usage+cost`, threshold-50 suppression of flags,
rendering, and rejection of reversed periods and non-numeric usage.

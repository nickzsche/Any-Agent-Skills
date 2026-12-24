---
name: stock-reorder-point
description: Use when a safety stock and reorder point must be computed from daily demand, lead time and a target service level.
---

# Stock Reorder Point

Computes safety stock and the reorder point for a single SKU using demand
variability over the lead time: `ROP = d × L + z × σ_d × √L`. It does not handle
variable lead time, periodic review or multi-echelon inventory.

## When to use

- Setting a reorder trigger for a warehouse item or shop shelf.
- Comparing what a 95 % and a 99 % service level cost in buffer stock.
- Checking whether an existing reorder point is over- or under-stocked.

Not for: lead-time variability (add `z × d × σ_L`), seasonal demand or
new products with no history.

## Inputs

- `--daily` mean daily demand.
- `--lead-days` supplier lead time in days.
- `--daily-std` standard deviation of daily demand.
- `--service` service level in percent, default 95.
- Optional `--json`.

## Steps

1. Pull at least 30 days of demand; compute mean and standard deviation.
2. Confirm the lead time with the supplier.
3. Run the script; the second line is the reorder point in units.
4. Round up to the pack size when you configure it in the system.

## Expected output

Lead-time demand, safety stock with its z value, and the reorder point in units.

## Worked example

```bash
$ python3 scripts/reorder_point.py --daily 40 --lead-days 7 --daily-std 8
lead-time demand 280.0 + safety stock 34.82 (z=1.6449)
reorder point 314.82 units
```

Sell 40 a day with a one-week lead: order when stock hits 315. With
`--service 99` the buffer grows to about 49 units — the cost of fewer
stock-outs is ~14 extra units on the shelf.

## Failure cases

- **Service level outside (50, 100)** raises `ValueError`.
- **Lead time ≤ 0** or negative demand/std raises `ValueError`.
- **Zero variability** gives zero safety stock — correct only if demand truly
  never varies; a single stock-out invalidates it.
- **Normal-distribution assumption** underestimates buffer for lumpy or
  long-tail demand; use a higher service level or a simulation.

## Verify

```bash
python3 scripts/reorder_point.py --self-test
```

Checks lead-time demand, the 95 % safety stock and reorder point, the z value
at 99.5 % against the normal quantile, zero-variability behaviour and rejection
of a 50 % service level.

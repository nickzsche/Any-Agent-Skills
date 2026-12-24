---
name: rain-catchment-yield
description: Use when a roof area and annual rainfall must be turned into harvested rainwater litres and compared with daily water use.
---

# Rain Catchment Yield

Estimates annual rainwater harvest from a roof using the 1 mm on 1 m² = 1 L
rule, applies runoff and filter losses, and compares the result to daily
consumption. It does not size pumps, model monthly storage or size a tank for
dry-season autonomy — the tank line only says how many days a full tank lasts.

## When to use

- Sizing a rain barrel or cistern for a house or shed.
- Checking whether a roof can cover garden irrigation or toilet flushing.
- Comparing two roof areas for the same water demand.

Not for: storm-water drainage design (peak flow, not annual volume) or
potable-water treatment.

## Inputs

- `--roof-m2` roof footprint in m² (plan area, not slope length).
- `--rain-mm` annual rainfall in mm.
- `--daily-l` average daily water use in litres.
- `--runoff` roof runoff coefficient, default 0.8 (tiles/metal; 0.6 for gravel).
- `--filter` first-flush/filter efficiency, default 0.9.
- Optional `--tank-l` tank size, `--json`.

## Steps

1. Measure the roof plan area from a drawing or satellite map.
2. Look up annual rainfall for the location.
3. Run the script with daily use; read `covers` percentage.
4. If below 100 %, the `roof needed` line tells you the area required for full
   coverage, or reduce demand.

## Expected output

Annual yield in litres and average litres per day, coverage percentage of daily
use, roof area needed for full coverage, and tank autonomy in days if a tank
size is given.

## Worked example

```bash
$ python3 scripts/catchment.py --roof-m2 100 --rain-mm 650 --daily-l 120 --tank-l 5000
annual yield 46800.0 L  (average 128.2 L/day)
daily use 120 L -> covers 106.8%; roof needed for full coverage 93.6 m2
tank 5000 L lasts 41.7 days at this use
```

A 100 m² roof in a 650 mm climate yields about 46 800 L a year — enough for
120 L/day on average, but only if storage bridges the dry months.

## Failure cases

- **Runoff or filter outside (0, 1]** raises `ValueError`.
- **Negative roof area or rainfall** raises `ValueError`.
- **Daily use ≤ 0** raises `ValueError`.
- **Slope area instead of plan area** overestimates yield; rain falls on the
  plan projection.
- **Annual average hides seasonality** — a 650 mm climate with a three-month
  dry season needs storage, not a bigger roof.

## Verify

```bash
python3 scripts/catchment.py --self-test
```

Checks the 1 mm × 1 m² = 0.72 L after default losses, the worked example
numbers, tank autonomy, the under-coverage case and rejection of a runoff
coefficient above 1.

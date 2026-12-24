---
name: moving-box-estimate
description: Use when a moving or storage list needs an estimate of boxes by size and weight.
---

# Moving Box Estimate

Turns an item list with dimensions and weights into an estimate of moving boxes
by size, using volume and a per-box weight cap with greedy packing. It is a
planning estimate: real packing loses space to padding, odd shapes are assumed
rectangular, and fragile/stacking rules are not modelled.

## When to use

- Buying boxes for a move or a storage unit and wanting counts by size.
- Deciding whether a large SUV / van trip will fit the load.
- Sanity-checking a moving company's quote ("we estimate 12 medium").
- Finding items too big or heavy for standard boxes (flagged unpackable).

Not for: exact packing (bin packing is NP-hard; this is first-fit greedy),
furniture disassembly, or fragile item separation — add 10-20% buffer yourself.

## Inputs

- CSV with `name,length_cm,width_cm,height_cm,weight_kg` and optional `quantity`.
- Default box types: small 25 L / 10 kg, medium 60 L / 15 kg, large 110 L / 20 kg,
  XL 200 L / 25 kg (values in `DEFAULT_SIZES` in the script).
- Optional `--json`.

## Steps

1. Measure each item's bounding box in centimetres and its weight in kg.
2. Run the script; volume is computed as L×W×H / 1000 litres, times quantity.
3. Read `total boxes` and the per-size breakdown — that is your shopping list.
4. Check `fill_pct`: 60-75% is realistic packing; over 85% means the estimate is
   optimistic once padding is added.
5. If anything is `unpackable`, it exceeds every box by weight or volume — plan
   a crate, a vehicle slot, or movers for it.
6. Re-run with `--json` if you want to feed the box counts into a checklist.

## Expected output

Items packed, one line per box size with count, total boxes, volume used
against total capacity with fill percentage, total weight, and an unpackable
list with reasons. Exit code 1 when any item is unpackable.

## Worked example

```bash
$ python3 scripts/box_estimate.py examples/items.csv
Moving box estimate: examples/items.csv
items packed     6
  medium   x2
  small    x4
total boxes      6
volume used      143.1 / 220 L (65.1% fill)
total weight     45 kg
unpackable       1
  - fridge: heavier than the biggest box limit
```

Three 15 L book boxes, a 16 L lamp, a 55 L kitchen crate, and a 27 L monitor
pack into 4 small + 2 medium boxes at 65% fill; the 60 kg fridge exceeds the
25 kg XL cap and must be moved separately.

## Failure cases

- **Non-rectangular items**: a lamp with a shade is boxed by its bounding
  dimensions, often overestimating volume; that is safer than the opposite.
- **Greedy packing waste**: three 15 L books each start a new 25 L box instead
  of two per medium box; the estimate can run high. Manually check
  `box_counts` on small-item-heavy lists.
- **Weight vs volume mismatch**: heavy compact items (books) hit the small box's
  10 kg limit; the code checks both constraints and creates a new box as needed.
- **Item heavier than the largest box** is reported unpackable even if it fits
  volumetrically; raise the XL weight in `DEFAULT_SIZES` if you have stronger
  boxes.
- **No `quantity` column** means quantity 1 per row; duplicate rows instead.
- **Missing dimension** raises `KeyError` — every row needs all five columns.

## Verify

```bash
python3 scripts/box_estimate.py --self-test
```

The self-test packs two 15 L/8 kg books and a 16 L/2 kg lamp plus a 60 kg
fridge: asserts 3 boxes, all `small`, 46.0 L used, and the fridge reported
unpackable.

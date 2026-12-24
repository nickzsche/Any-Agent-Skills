---
name: unit-price-compare
description: Use when grocery or supplier prices are in different pack sizes and units and you need the true cheapest per unit.
---

# Unit Price Compare

Normalises each line of a shopping list to a comparable unit price — per 100 g
for mass, per 100 ml for volume, per each for countable items — and ranks the
options inside each dimension. It compares prices only; it does not model
quality, promotions, loyalty points or delivery fees.

## When to use

- A shelf shows 500 g pasta at 1.20 and 1 kg flour at 2.00 and you want the
  cheapest per 100 g without doing the arithmetic in your head.
- Checking whether a "family pack" is actually cheaper per unit than two small
  ones.
- Comparing supplier quotes in mixed units (kg vs lb, litre vs fluid ounce).
- Building a price book for a small food business.

Not for: multi-buy offers ("3 for 2"), member prices, or products sold by
volume and drained weight (e.g. tinned goods where the pack says 400 g net).
Units must be one of g, kg, mg, oz, lb, ml, cl, l, floz, ea, pc, pcs, unit,
item.

## Inputs

- CSV with `name,price,qty,unit`, either as a file argument or on stdin. A
  header row is optional; a four-column row whose second cell is numeric is
  treated as data.
- `--json` for a machine-readable list and per-dimension winners.

## Steps

1. Write or export the basket as CSV:
   `name,price,qty,unit` (one item per row).
2. Run `python3 scripts/unit_price.py basket.csv`.
3. Read the ranked block per dimension. Mass and volume convert across units
   (`kg`/`g`/`oz`/`lb`, `l`/`ml`/`floz`); count items are compared per piece.
4. Pick the cheapest row per dimension — or the one that wins after accounting
   for what you will actually use.
5. For a different basis (e.g. per kg), multiply the per-100 g figure by 10;
   the JSON output gives the exact unrounded-by-display price.

## Expected output

One ranked table per dimension present, with rank, item, price, pack size and
normalised unit price, followed by a `Cheapest per dimension` summary.
`--json` returns `items` and `cheapest`.

## Worked example

`examples/basket.csv` has pasta, flour, olive oil and bread:

```bash
$ python3 scripts/unit_price.py examples/basket.csv
Mass (per 100g)
  Rank  Item                      Price       Size  Unit price
  1     Flour                      2.00       1 kg      0.2000
  2     Pasta                      1.20      500 g      0.2400
Volume (per 100ml)
  Rank  Item                      Price       Size  Unit price
  1     Olive oil                 12.99     750 ml      1.7320
Count (per ea)
  Rank  Item                      Price       Size  Unit price
  1     Bread                      2.50       1 ea      2.5000
Cheapest per dimension:
  mass: Flour at 0.2000/100g
  volume: Olive oil at 1.7320/100ml
  count: Bread at 2.5000/ea
```

Flour at 2.00/kg works out to 0.20 per 100 g, beating pasta's 0.24 per 100 g
even though the flour pack costs more.

## Failure cases

- **Unknown unit** (e.g. `furlong`, `pack`) exits 2 naming the item; add the
  unit or convert the quantity first.
- **Zero or negative quantity** exits 2; a row with price 0 is allowed and
  ranks first, so remove freebies if you only want paid items.
- **Mixed dimensions are never ranked together**: a bottle of oil cannot be
  compared with a loaf of bread; the report separates mass, volume and count.
- **Fluid ounces vs weight ounces**: `floz` is volume, `oz` is mass; dry
  ounces are not the same thing.
- **Wrong unit choice** (e.g. `ea` for a 6-pack) compares packs, not cans;
  enter the per-can quantity and price if that is the real comparison.
- **Rows with more or fewer than four columns** are rejected with a message.

## Verify

```bash
python3 scripts/unit_price.py --self-test
```

The self-test checks 500 g at 1.20 → 0.24/100 g, 1 kg at 2.00 → 0.20/100 g,
750 ml at 12.99 → 1.732/100 ml, per-each pricing, optional header parsing and
rejection of unknown units and zero quantities.

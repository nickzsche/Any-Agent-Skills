---
name: filament-print-cost
description: Use when a slicer gives filament grams and print hours and you need the cost of that print in filament and electricity.
---

# Filament Print Cost

Estimates the filament cost and electricity cost of a 3D print from the grams
and hours the slicer reports. Material presets supply a default spool price
when you do not give one. It is a cost estimate; it does not price labour,
machine wear, failed prints or markup.

## When to use

- Quoting a customer for a one-off part.
- Deciding whether a 1 kg spool is enough for a batch.
- Comparing PLA against PETG or TPU for the same model.

Not for: business pricing that must include labour, depreciation and
failure rate — add those on top.

## Inputs

- `--grams`, `--hours`: from the slicer preview.
- `--material`: pla (default), petg, abs, tpu, pa, wood — sets the default
  spool price.
- `--spool-grams` (default 1000), `--spool-price` (overrides the preset).
- `--power-w` (default 120), `--kwh-price` (default 0.30).
- `--json` for machine output.

## Steps

1. Note the grams and estimated time from the slicer.
2. Run `python3 scripts/print_cost.py --grams 120 --hours 4.5`.
3. Pass `--spool-price` for your actual filament and `--kwh-price` for your
   tariff when the defaults are off.
4. For a quote, add labour and a failure margin to the total.

## Expected output

Filament (as % of spool and cost), energy (kWh and cost) and the total.

## Worked example

```bash
$ python3 scripts/print_cost.py --grams 120 --hours 4.5
Filament   12.0% of spool  -> 2.40
Energy     0.54 kWh          -> 0.16
Total                          2.56
```

120 g of a 20.00 PLA spool is 2.40; 4.5 h at 120 W is 0.54 kWh, 0.16 at
0.30/kWh.

## Failure cases

- **Missing grams or hours** is a usage error; both come from the slicer.
- **Unknown material** exits 2 listing the options; add its price to the
   `SPOOL_PRICE` table if you buy it often.
- **Spool price excludes shipping**: a "cheap" spool can cost half again
   after delivery — use the delivered price.
- **Power draw varies**: a heated bed cycles; 120 W is a reasonable average
   for a mid-size printer, not a measurement.
- **Failed prints**: multiply by your failure rate (e.g. ×1.15) separately.

## Verify

```bash
python3 scripts/print_cost.py --self-test
```

The self-test checks the 100 g / 10 h example (2.00 filament, 0.36 energy),
the zero case and the TPU preset price.

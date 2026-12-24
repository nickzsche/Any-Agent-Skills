---
name: paint-coverage-estimate
description: Use when estimating how much paint a room needs from its dimensions and openings.
---

# Paint Coverage Estimate

Computes paintable wall area from room length, width and height, subtracts
standard doors and windows, optionally adds the ceiling, and turns area into
liters of paint for N coats at a given coverage, with waste margin. Ideal for a
shopping-list number before buying paint.

## When to use

- Buying paint for one room and you want liters, not "one coat looks thin".
- Comparing two rooms or a repaint vs full repaint.
- Checking a painter's quote against the room dimensions.
- Estimating a ceiling-only refresh.

Not for: exterior siding, textured/porous surfaces (coverage drops — raise
`--waste` or lower `--coverage`), primer coats as a separate pass, or trim/skirting.

## Inputs

- `--length`, `--width`, `--height` in meters.
- `--doors` and `--windows` counts (each door 1.7 m², each window 1.4 m²;
  standard sizes).
- `--coats` (default 2), `--coverage` m² per liter per coat (default 10),
  `--waste` fraction (default 0.1 = 10 %).
- `--ceiling` flag to include the floor-area ceiling in the total.

## Steps

1. Measure the room's length, width, and wall height in meters.
2. Count doors and windows; if openings are unusual sizes, subtract them by
   hand from `painted area` afterwards instead of using `--doors/--windows`.
3. Run the script with coat count and the coverage printed on the can.
4. Read `paint needed` (liters) and `-> buy N L` (rounded up); buy in can
   sizes that cover N.
5. For a second color on one wall, compute that wall separately:
   `2 * (L or W) * H` minus its openings.

## Expected output

Lines for `wall area` (openings deducted), optional `ceiling area`,
`painted area`, `coats` with coverage/waste, and `paint needed ... -> buy N L`.

## Worked example

```bash
$ python3 scripts/paint_estimate.py --length 4.5 --width 3.6 --height 2.6 --doors 1 --windows 1
wall area        39.02 m^2 (openings deducted)
painted area     39.02 m^2
coats            2  (coverage 10 m^2/L, waste 10%)
paint needed     8.58 L  -> buy 9 L
```

Two walls are 2 × 4.5 × 2.6, the other two 2 × 3.6 × 2.6, total 42.12 m²; minus
1.7 and 1.4 for the door and window gives 39.02 m². At 2 coats with 10 m²/L and
10 % waste that is 8.58 L, so buy 9 L (e.g. a 5 L + a 4 L can, or two 5 L).

## Failure cases

- **Openings bigger than walls**: if `--doors/--windows` exceed the wall area
  the script raises `net wall area <= 0` and exits 1.
- **Coverage is per coat**: 10 m²/L with 2 coats is 5 m²/L per liter total;
  the script multiplies area by coats, so pass the can's per-coat figure.
- **Non-standard openings**: a sliding door (≈3.5 m²) or picture window
  (≈2.5 m²) will be under/over-deducted; adjust area afterwards.
- **Porous or dark-to-light repaint**: expect coverage to drop 15–30 %; lower
  `--coverage` or raise `--waste`.
- **Meters only**: dimensions in feet must be converted (× 0.3048).
- **Ceiling color same as walls**: `--ceiling` adds it to the same liter count;
  for a different ceiling paint, run with `--ceiling` alone (e.g. length and
  width only, height ignored) and add the two liter totals.

## Verify

```bash
python3 scripts/paint_estimate.py --self-test
```

Asserts the 39.02 m² wall area and 8.58 L total for the worked example, ceiling
inclusion, a single-coat single-room case, and ValueError on zero length, zero
coats, and openings that exceed the wall area.

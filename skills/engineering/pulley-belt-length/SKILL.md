---
name: pulley-belt-length
description: Use when sizing an open flat/V-belt between two pulleys of known pitch diameter and centre distance.
---

# Pulley Belt Length

Computes the exact open-belt length for two pulleys from their pitch
diameters and centre distance, plus wrap angles and speed ratio. It does not
cover crossed belts, multi-pulley serpentine paths, belt tension or torque
capacity — pick a stock belt length and confirm with the manufacturer's
tension/torque tables.

## When to use

- Designing a drive and need the belt length before ordering.
- Given a stock belt length, check whether the centre distance can be adjusted
  (solve numerically by varying `--center-mm`).
- Checking whether the small pulley has enough wrap for a tensioner-free drive.

Not for: timing-belt tooth count (use pitch × teeth), chain drives, or
idler-equipped serpentine layouts.

## Inputs

- `--big-mm` large pulley pitch diameter.
- `--small-mm` small pulley pitch diameter.
- `--center-mm` fixed centre distance.
- Optional `--json`.

## Steps

1. Measure pitch diameters (not outer diameters — for V-belts subtract the
   pitch-line offset printed in the catalogue).
2. Measure centre distance between shafts.
3. Run the script; read `belt length`, `speed ratio` and both wrap angles.
4. If `small wrap` is below ~120°, plan an idler or shorten the drive; the
   belt will slip under load.
5. Pick the nearest stock belt length and re-run with the adjusted centre
   distance so the tensioner has take-up range.

## Expected output

Belt length in mm, speed ratio (big:small), and the wrap angle on each
pulley, with a warning when the small-pulley wrap is under 120°.

## Worked example

```bash
$ python3 scripts/belt_length.py --big-mm 120 --small-mm 40 --center-mm 300
Open belt, 120 mm / 40 mm pulleys, 300 mm apart
belt length      856.7 mm
speed ratio      3.00:1
wrap big/small   195.3° / 164.7°
```

A 3:1 drive with 300 mm between shafts needs an 857 mm belt; the small
pulley still wraps 164.7°, so no idler is needed. Equal pulleys reduce to the
familiar `L = 2C + πD` (100 mm pulleys 300 mm apart → 914.2 mm).

## Failure cases

- **Centre distance shorter than the sum of radii** raises `ValueError` —
  the pulleys physically overlap.
- **Using outer diameter instead of pitch diameter** on a V-belt makes the
  belt 5–15 mm too long or short; the pitch line is not the outer surface.
- **Wrap below 120° on the small pulley** prints a warning; the formula is
  still correct but the drive will slip.
- **Negative or zero inputs** raise `ValueError`.

## Verify

```bash
python3 scripts/belt_length.py --self-test
```

Checks the equal-pulley case against `2C + πD`, 180° wrap for equal pulleys,
the 120/40/300 mm drive → 856.67 mm, and rejection of an impossible centre
distance.

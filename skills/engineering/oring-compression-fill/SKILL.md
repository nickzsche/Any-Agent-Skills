---
name: oring-compression-fill
description: Use when sizing an O-ring seal in a gland to check squeeze and groove fill.
---

# O-ring Compression & Fill

Computes O-ring squeeze (radial or axial gland), groove fill and a friction /
leak warning from the O-ring cross-section and gland dimensions. It does not
cover material compatibility, temperature swell, vacuum or high-pressure
anti-extrusion rings — confirm those in the manufacturer's handbook.

## When to use

- Designing a face seal or piston seal groove and need the squeeze right.
- Checking an existing groove against a standard O-ring size.
- Deciding whether a groove is too tight (over-fill) or too loose.

Not for: quad-rings, U-cups or metal seals.

## Inputs

- `--cs-mm` O-ring cross-section diameter.
- `--groove-width-mm` groove width.
- `--groove-depth-mm` groove depth.
- Optional `--free-id-mm` and `--groove-id-mm` to compute stretch.
- Optional `--json`.

## Steps

1. Measure (or look up) the O-ring cross-section and the groove width/depth.
2. Run the script.
3. Keep squeeze in the 15–30 % band (20–25 % ideal). Squeeze below ~10 %
   may not seal; above ~35 % the ring won't fit and friction rises sharply.
4. Keep groove fill below ~85 % so the ring has room for thermal swell.
5. If stretch is given, keep it in the 1–5 % range.

## Expected output

Squeeze percent, groove fill percent, stretch percent (if given), and
warnings when any value is out of range.

## Worked example

```bash
$ python3 scripts/oring_gland.py --cs-mm 2.62 --groove-width-mm 3.6 --groove-depth-mm 2.0 --free-id-mm 9.19 --groove-id-mm 8.9
O-ring cs 2.62 mm in 3.6 x 2.0 mm gland
squeeze          23.7 %
groove fill      74.9 %
stretch          3.3 %
OK
```

A 2.62 mm cross-section in a 3.6 × 2.0 mm groove gives 23.7 % squeeze and
74.9 % fill — both in range, though fill is getting close to the 85 % cap so
a wider groove (3.8 mm) is the safer choice for hot service.

## Failure cases

- **Groove deeper than the cross-section** gives zero/negative squeeze — the
  ring is not compressed and will leak.
- **Fill above 85 %** warns: the ring has no room to expand when hot and may
  extrude or burst the groove.
- **Groove narrower than the cross-section** raises `ValueError`.
- **Negative or zero inputs** raise `ValueError`.

## Verify

```bash
python3 scripts/oring_gland.py --self-test
```

Checks the worked example (23.66 % squeeze, 74.88 % fill, 3.26 % stretch), a
zero-squeeze warning, an over-fill warning and rejection of a too-narrow groove.

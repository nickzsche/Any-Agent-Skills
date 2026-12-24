---
name: fluid-type-clamp
description: Use when a font size should scale smoothly between two viewport widths with CSS clamp().
---

# Fluid Type Clamp

Generates the `clamp()` expression for a font size that grows linearly from a
minimum at the smallest viewport to a maximum at the largest, with the linear
part expressed in `vw` so it tracks the viewport exactly. It does not handle
non-linear easing, container queries or `rem`-only layouts that must ignore
viewport width.

## When to use

- A heading should be 16 px on a 360 px phone and 24 px on a 1440 px desktop.
- You have a type scale and want each step to scale between the same two
  breakpoints.
- Replacing a hand-tuned `clamp()` that overshoots at one end.

Not for: fluid spacing/padding (same math, different property — reuse the
formula), print, or container-query-driven type.

## Inputs

- `--min-vw` smallest viewport width in px.
- `--max-vw` largest viewport width in px.
- `--min-px` font size at the smallest viewport.
- `--max-px` font size at the largest viewport.
- `--root-px` root font size for the `rem` variant, default 16.
- Optional `--json`.

## Steps

1. Decide the two breakpoints you actually support (e.g. 360 and 1440).
2. Pick the font size at each end from your type scale.
3. Run the script; paste the `font-size` declaration it prints.
4. Check the result at both breakpoints and one in between; the formula is
   linear in between and flat outside the range.

## Expected output

A `clamp()` in px and an equivalent in rem, plus the slope and intercept so
you can spot-check at any viewport width.

## Worked example

```bash
$ python3 scripts/fluid_type.py --min-vw 360 --max-vw 1440 --min-px 16 --max-px 24
font-size: clamp(16px, 13.33px + 0.74vw, 24px);
/* rem variant */ font-size: clamp(1.000rem, 0.833rem + 0.74vw, 1.500rem);
slope 0.7407 vw/px-range, intercept 13.33px; flat below 360px and above 1440px
```

At 900 px the expression evaluates to 20 px — exactly halfway between the two
sizes, as expected for a linear scale. Below 360 px it stays at 16 px; above
1440 px it caps at 24 px.

## Failure cases

- **Max viewport ≤ min viewport** raises `ValueError`; the slope would be
  negative or infinite.
- **Max size smaller than min size** raises `ValueError`.
- **Min size ≤ 0** raises `ValueError`.
- **Intercept drifts from hand calculations** because the slope is rounded to
  two decimals in the printed CSS; the `--json` output keeps four decimals.
- **User zoom**: `vw` units do not track browser zoom the way `rem` does;
  prefer the rem variant when accessibility zoom matters.

## Verify

```bash
python3 scripts/fluid_type.py --self-test
```

Checks the 360/1440 → 16/24 px mapping at 360, 900 and 1440 px, the exact
CSS string, a zero-slope case when both sizes are equal, and rejection of
inverted or non-positive inputs.

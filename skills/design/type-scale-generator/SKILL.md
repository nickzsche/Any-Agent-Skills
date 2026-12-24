---
name: type-scale-generator
description: Use when a UI needs a consistent type scale and the sizes are currently picked by eye. Generates a modular scale from a base size and ratio as CSS custom properties plus a px/rem table with line heights.
---

# Type Scale Generator

Type sizes picked by eye drift into 14px here, 15px there and two 18px variants. This
generates a modular scale from one base size and one ratio, emitting CSS custom
properties with px comments and a reference table with suggested line heights.

## When to use

- Starting a design system or refactoring a CSS file with ad-hoc font sizes.
- Deciding between a tight (1.2), classic (1.25) or dramatic (1.333) scale.
- Producing `:root` tokens for body, small print, headings and display text.
- Aligning design and frontend on one size table.

Not for: fluid clamp()-based scales across viewports, vertical rhythm/spacing scales
(use the same ratio separately for spacing), or font-family pairing.

## Inputs

- `--base`: body font size in px (default 16).
- `--ratio`: modular ratio, > 1 (common: 1.2 minor third, 1.25 major third, 1.333
  perfect fourth, 1.5 perfect fifth).
- `--min` / `--max`: levels to emit, default `-1` to `4` (11 levels max).
- `--prefix`: CSS variable prefix, default `text`.

## Steps

1. **Pick the base and ratio** from the design's intent: 1.25 is safe and calm, 1.333
   gives clearer hierarchy, 1.5 is dramatic and needs short headings.
2. **Generate the scale**:

   ```bash
   python3 scripts/type_scale.py --base 16 --ratio 1.25 --min -1 --max 4
   ```

3. **Copy the `:root` block** into your global CSS. Variable names run `xs`, `base`,
   `md`, `lg`, `xl`, `2xl`, ... at levels -1..4.
4. **Use the line-height column** in the same comment or set a `--leading-*` token
   from it: 1.5 for body sizes (<20px), 1.35 for 20–31px, 1.15 for 32px and up.
5. **Check the extremes**: the smallest step should stay readable (≥12px for print-like
   small text); if not, raise `--base` or use `--min -1` only. The largest step should
   fit your longest heading word on mobile.
6. **Round in the CSS if needed** (to 2–3 decimals) — keep the table as the reference
   for design handoff.

## Expected output

```
:root {
  --text-xs: 0.800rem;  /* 12.80px, lh 1.5 */
  --text-base: 1.000rem;  /* 16.00px, lh 1.5 */
  --text-md: 1.250rem;  /* 20.00px, lh 1.35 */
  --text-lg: 1.562rem;  /* 25.00px, lh 1.35 */
  --text-xl: 1.953rem;  /* 31.25px, lh 1.35 */
  --text-2xl: 2.441rem;  /* 39.06px, lh 1.15 */
}

level  name    rem       px      line-height
  -1  xs       0.800rem   12.80  1.5
   0  base     1.000rem   16.00  1.5
   1  md       1.250rem   20.00  1.35
   2  lg       1.562rem   25.00  1.35
   3  xl       1.953rem   31.25  1.35
   4  2xl      2.441rem   39.06  1.15
```

## Worked example

With a 16px base and the classic major-third ratio 1.25, levels -1..4:

```bash
$ python3 scripts/type_scale.py --base 16 --ratio 1.25 --min -1 --max 4
:root {
  --text-xs: 0.800rem;  /* 12.80px, lh 1.5 */
  --text-base: 1.000rem;  /* 16.00px, lh 1.5 */
  --text-md: 1.250rem;  /* 20.00px, lh 1.35 */
  --text-lg: 1.562rem;  /* 25.00px, lh 1.35 */
  --text-xl: 1.953rem;  /* 31.25px, lh 1.35 */
  --text-2xl: 2.441rem;  /* 39.06px, lh 1.15 */
}

level  name    rem       px      line-height
  -1  xs       0.800rem   12.80  1.5
   0  base     1.000rem   16.00  1.5
   1  md       1.250rem   20.00  1.35
   2  lg       1.562rem   25.00  1.35
   3  xl       1.953rem   31.25  1.35
   4  2xl      2.441rem   39.06  1.15
```

Paste the `:root` block into the stylesheet and replace hard-coded `font-size`
declarations with `var(--text-md)` etc. The 2.441rem display size (39px) at line
height 1.15 fits a hero heading; 31.25px at 1.35 is the H2.

## Failure cases

- **Ratio too large for the content**: 1.618 makes the top step 6× body — headings
  wrap on mobile and dominate. Cap with `--max 3` or use 1.25/1.333.
- **Too many steps**: more than ~8 levels gives indistinguishable neighbors and a
  maintenance table nobody remembers. Emit only the levels you use.
- **If your design uses a 14px base**, remember accessibility: body text below 16px on
  the web is harder to read, and zooming breaks fixed layouts. Prefer 16.
- **Ratios ≤ 1** are rejected (exit 2); "smaller with each step" is a descending
  scale, not a modular scale — use negative levels instead.
- **No fluid responsiveness**: sizes are fixed at one viewport. For fluid typography,
  wrap these values in `clamp(min, vw, max)` using the table as the max/min anchors.
- **Line-height thresholds are heuristics**, not a substitute for checking wrapping in
  the real font; large display headings may need 1.05 or 1.1.

## Verify

```bash
python3 scripts/type_scale.py --self-test
```

Asserts base level is exactly 16px/1rem, level 4 is ~39.06px, level -1 is 0.8rem,
the line-height buckets switch at 20px and 32px, the CSS output contains the expected
variable lines, and ratio ≤ 1 raises.

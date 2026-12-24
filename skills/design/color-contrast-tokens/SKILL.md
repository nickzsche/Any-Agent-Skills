---
name: color-contrast-tokens
description: Use when a design system's color tokens must meet WCAG contrast before shipping, or when a palette looks fine to the eye but fails accessibility audits. Extracts color tokens from CSS, computes WCAG 2.1 contrast ratios for the pairs you name, and reports AA/AAA pass or fail.
---

# Color Contrast Tokens

Stop guessing whether `--text-muted` on `--surface-1` is readable. This skill pulls the
color tokens straight out of the CSS that ships, computes the WCAG 2.1 relative-luminance
ratio for each foreground/background pair, and fails loudly on the pairs that do not pass.

## When to use

- Design-system or theme tokens exist in CSS custom properties and you need an audit.
- A leftover palette is being reused (dark mode added, brand color changed) and contrast
  may have silently regressed.
- Someone asks "is this grey accessible?" and you need a number, not an opinion.

Not for: gradients, images, transparency over photos, or non-text contrast like borders
For raw `#hex` foreground/background pairs with no CSS file, use `theme-contrast-matrix`;
this skill reads tokens out of a stylesheet.
(those need the 3:1 UI-component rule and manual review).

## Inputs

- Path to a CSS file containing `--token: #hex` (or `rgb()`/`hsl()`) declarations.
- The foreground/background pairs to check as `fg:bg` using token names without the leading
  `--`, e.g. `text:bg,text-muted:surface-1` (a leading `--` is accepted too, but a value
  starting with `--` on the command line needs `--pairs="--text:--bg"` to avoid being read
  as a flag).
- Optional threshold: `--min 4.5` (default, AA normal text) or `--min 3` (large text / UI).

## Steps

1. Dump the tokens the script found, to confirm the file and parsing are right:

   ```bash
   python3 scripts/contrast.py --css theme.css --list
   ```

2. Check the pairs that actually ship together:

   ```bash
   python3 scripts/contrast.py --css theme.css --pairs="text:bg,text-muted:surface-1,accent:bg"
   ```

3. For each FAIL, adjust *one* token at a time (usually darken the text or lighten the
   surface) and re-run. The report shows the ratio and which level it clears
   (`AAA`, `AA`, `AA-large only`, `fail`), so you can see how far off it is.
4. Re-run without a filter; every pair must be `PASS` or explicitly waived with a comment
   in the CSS explaining why (e.g. decorative text).

## Expected output

```
PAIR                              RATIO   LEVEL        VERDICT
--text on --bg                    14.32:1 AAA          PASS
--text-muted on --surface-1        2.71:1 none         FAIL (needs 4.50)
--accent on --bg                   3.10:1 AA-large     PASS (large text only)
--text on --surface-1             11.05:1 AAA          PASS
```

Exit code 0 when every pair meets the threshold, 1 otherwise.

## Worked example

`examples/theme.css` defines `--bg: #ffffff`, `--text: #111827`, `--text-muted: #b9b9b9`,
`--accent: #3b82f6`:

```bash
$ python3 scripts/contrast.py --css examples/theme.css --pairs="text:bg,text-muted:bg,accent:bg"
PAIR                     RATIO  LEVEL      VERDICT
--text on --bg          17.74:1  AAA        PASS
--text-muted on --bg     1.96:1  none       FAIL (needs 4.50)
--accent on --bg         3.68:1  AA-large   FAIL (needs 4.50)
```

Fix: darken `--text-muted` to `#6b7280` (4.83:1 → AA) and use `--accent` only for text
≥ 24px or bold 18.66px, or darken it to `#2563eb` for normal-size links.

## Failure cases

- **`color-mix()`, `rgba()` with alpha, `currentColor`, CSS variables that reference other
  variables** — the script resolves one level of `var()` but ignores alpha and `color-mix`.
  It reports those tokens as `unresolved` and skips the pair instead of guessing.
- **Semi-transparent overlays over a photo**: contrast is ratio-dependent on the image.
  Not measurable here; treat as manual review.
- **HSL values** are converted, but out-of-gamut colors after conversion are flagged; check
  the rendered pixel, since browsers gamut-map differently.
- A ratio of exactly 4.48 rounds to 4.5 if you round to one decimal — the script compares
  the unrounded ratio against the threshold, so near-misses fail. That is intentional.

## Verify

```bash
python3 scripts/contrast.py --self-test
```

Asserts black-on-white is 21:1, white-on-white is 1:1, `#767676` on white passes AA at
4.54:1, and that unresolved tokens are skipped rather than counted as passes.

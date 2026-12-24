---
name: color-contrast-tokens
description: Use when text and background colours must meet WCAG contrast before shipping, given either as CSS custom-property tokens or as plain hex pairs, or when a palette looks fine to the eye but fails an accessibility audit.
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
(those need the 3:1 UI-component rule and manual review).

## Inputs

- `--css FILE` with `--token: #hex` (or `rgb()`/`hsl()`) declarations. Not needed when every
  pair is written in hex.
- The foreground/background pairs to check as `fg:bg` using token names without the leading
  `--`, e.g. `text:bg,text-muted:surface-1` (a leading `--` is accepted too, but a value
  starting with `--` on the command line needs `--pairs="--text:--bg"` to avoid being read
  as a flag). Either side can be a hex colour: `"#767676:#ffffff"` or `"text:#fff"`. Quote
  it, because `#` starts a shell comment.
- Optional threshold: `--min 4.5` (default, AA normal text) or `--min 3` (large text / UI).
- `--json` for machine output.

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
   (`AAA`, `AA`, `AA-large`, `none`), so you can see how far off it is.
4. Re-run without a filter; every pair must be `PASS` or explicitly waived with a comment
   in the CSS explaining why (e.g. decorative text).

## Expected output

One row per pair with the ratio, the best WCAG level it reaches, and `PASS`, `FAIL` or
`SKIP`. Exit status 0 when every pair passes, 1 when any pair fails or could not be
checked, 2 on bad input.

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
≥ 24px or bold 18.66px, or darken it to `#2563eb` for normal-size links. Check
both candidates without editing the file:

```bash
$ python3 scripts/contrast.py --pairs "#6b7280:#ffffff,#2563eb:#ffffff"
PAIR                     RATIO  LEVEL      VERDICT
#6b7280 on #ffffff       4.83:1  AA         PASS
#2563eb on #ffffff       5.17:1  AA         PASS
```

## Failure cases

- **`color-mix()`, `rgba()` with alpha, `currentColor`, `var()` with a fallback** are
  reported as `unresolved` and the pair is skipped instead of guessed. Plain `var(--x)`
  references are followed.
- **Semi-transparent overlays over a photo**: contrast is ratio-dependent on the image.
  Not measurable here; treat as manual review.
- **Light and dark themes in one file**: a token defined in `:root` and again under
  `[data-theme=dark]` keeps only the last value, with a `warning:` on stderr. Put each
  theme's block in its own file and audit them separately.
- **`SKIP (--x not defined)`**: the token name is misspelled or lives in another file. The
  exit status is 1, so a typo cannot pass in CI.
- **Named colours (`red`), `oklch()`, 8-digit hex** are unresolved. Convert them to 6-digit
  hex first; flatten any transparency onto the real background.
- A ratio of exactly 4.48 rounds to 4.5 if you round to one decimal — the script compares
  the unrounded ratio against the threshold, so near-misses fail. That is intentional.

## Verify

```bash
python3 scripts/contrast.py --self-test
```

Asserts black-on-white is 21:1, white-on-white is 1:1, `#767676` on white passes AA at
4.54:1, `#777` on white fails at 4.48:1, unresolved tokens are never counted as passes, and
a token redefined by a theme block is reported.

---
name: tap-target-size-audit
description: Use when CSS rules for buttons or links need checking against 44px tap targets.
---

# Tap Target Size Audit

Scans CSS rule blocks whose selector targets `button`, `.btn`, `a`, or
`[role=button]` and flags any explicit `width`, `height`, `min-width`, or
`min-height` below a threshold (44 px by default). It is a static heuristic on
declared pixel values only — it does not render the page, compute padding boxes,
or inspect flex/grid stretching.

## When to use

- Accessibility pass on a stylesheet: touch targets should be at least 44×44 px
  (WCAG 2.5.5, Apple HIG) or 48×48 dp (Material).
- Reviewing a design system's button and icon-button sizes in one pass.
- Catching icon buttons declared at 24px or 32px before mobile QA.
- Diffing a PR that touches button styles.

Not for: computed styles from a live DOM (use a browser audit for that), padding
that enlarges the hit area, inline styles in HTML, or CSS-in-JS. Run on the
source `.css` file; for SCSS compile first.

## Inputs

- Path to a CSS file.
- `--min` threshold in px (default 44).
- Optional `--json`.

## Steps

1. Point the script at the stylesheet (or a concatenated build).
2. Read `rules checked` — only target-selector rules that declare a px box are
   counted; padding-only rules (like `.btn { padding: 12px }`) are skipped
   because their real height depends on content.
3. For each flagged selector, confirm the small value is the final hit area, not
   a min-size that padding/flex later expands.
4. Fix by raising width/height to the threshold or adding `min-height` and
   `padding` that produce a 44px target.
5. Re-run until `flagged 0`, or accept documented exceptions (inline text links
   in dense tables are often exempted).

## Expected output

Header with file and threshold, `rules checked`, `flagged`, then each offending
selector with the specific declaration lines. Exit code 1 when anything is
flagged, 0 when clean.

## Worked example

```bash
$ python3 scripts/tap_target_audit.py examples/styles.css
Tap target audit: examples/styles.css (min 44px)
rules checked   2
flagged         2
  ! .btn-icon
      width 32px < 44px
      height 32px < 44px
  ! a.footer-link
      min-height 20px < 44px
```

`.btn-icon` is a 32px icon button and `a.footer-link` declares a 20px minimum
height; the padding-only `.btn` and `header a` rules are skipped and `.card` is
not a target selector.

## Failure cases

- **Padding-based sizing is skipped**: `.btn { padding: 6px }` on a 14px font
  produces a ~30px target and is not flagged. Audit those with a rendered-page
  tool or compute the line-height yourself.
- **Percentages and rem/em** values are ignored — only `px` declarations are
  read. Convert rem (×16) or extend the regex for your convention.
- **Nested/media-query blocks**: `@media` wrappers mean the outer regex sees the
  inner selectors as part of the enclosing block text in some structures; review
  `rules checked` if the count looks low.
- **`a` matches any selector containing the token**, including `a.nav`; the
  match is broad by design since links are the target, but class names like
  `.card` that merely contain "a" are excluded by the token boundary.
- **CSS custom properties** (`width: var(--btn-size)`) are not resolved.

## Verify

```bash
python3 scripts/tap_target_audit.py --self-test
```

The self-test parses a small CSS block: `button` with percent width is skipped,
`.btn` 32×32 is flagged for both dimensions, `a` min-height 24px is flagged,
`.headline` is ignored, and a `.btn` with height 48px passes clean.

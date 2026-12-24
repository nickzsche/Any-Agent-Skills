---
name: reduced-motion-audit
description: Use when CSS animations or transitions may ignore the user's prefers-reduced-motion setting.
---

# Reduced Motion Audit

Scans CSS for `animation`, `transition` and `scroll-behavior` declarations that
sit outside a `prefers-reduced-motion` media query and reports them with file
and line. It is a static check of stylesheets; it does not render pages,
inspect JavaScript-driven motion, or test with a real accessibility tree.

## When to use

- Before shipping a site with spinners, parallax, smooth scrolling or animated
  cards, to list rules that lack a reduced-motion fallback.
- Reviewing a design-system stylesheet after adding motion tokens.
- Auditing a page for vestibular-safety before an accessibility review.
- A quick CI gate that fails when new motion is added without a guard.

Not for: JavaScript animations (Framer Motion, GSAP, Web Animations API),
inline `<style>` blocks inside HTML, SVG SMIL animations, or video. Point the
tool at `.css`/`.scss` files only.

## Inputs

- One or more `.css` or `.scss` files, or directories (searched recursively).
- Optional `--json` for machine-readable output.

## Steps

1. Run the audit on your stylesheet directory or individual files.
2. For each reported line, confirm whether the motion is essential. Decorative
   transitions and spinning loaders should be disabled under reduced motion;
   essential progress indicators can stay but should reduce amplitude/speed.
3. Add or extend a guard block:

   ```css
   @media (prefers-reduced-motion: reduce) {
     .spinner { animation: none; }
     .card { transition: none; }
     html { scroll-behavior: auto; }
   }
   ```

   The tool treats anything inside a media query containing
   `prefers-reduced-motion` as covered, so one block at the end of the file can
   silence all findings.
4. Re-run and confirm the count reaches 0. Exit code is 1 when findings remain
   (useful in CI), 0 when clean.

## Expected output

`file:line  declaration` for each finding, followed by
`N motion rule(s) without a prefers-reduced-motion fallback in F of T file(s)`.

## Worked example

`examples/site.css` has an unguarded `.card` transition, a guarded spinner
inside the media query, an unguarded spinner rule after it, smooth scrolling
and an `animation: none` rule:

```bash
$ python3 scripts/motion_audit.py examples/site.css
examples/site.css:3  transition: transform 0.2s ease
examples/site.css:11  animation: spin 1s linear infinite
examples/site.css:12  scroll-behavior: smooth
3 motion rule(s) without a prefers-reduced-motion fallback in 1 of 1 file(s)
```

The spinner inside `@media (prefers-reduced-motion: reduce)` is ignored, as is
`animation: none`. Exit code is 1; adding the same media query around the other
three rules brings it to 0.

## Failure cases

- **Comments are stripped before scanning**, so commented-out motion is never
  reported, but a comment containing a brace is blanked safely.
- **Media query detection is substring based**: either
  `prefers-reduced-motion: reduce` or `no-preference` counts as a guard region.
  A `no-preference` block that contains motion would be skipped — rare, and
  worth fixing by hand.
- **SCSS nesting**: nested rules are brace-tracked, but `@mixin`/`@include`
  expansion is not resolved; motion declared in a mixin is attributed to the
  file containing the mixin.
- **Inline styles and JS**: not seen at all time.
- **Multi-line declarations**: the line reported is the line where the property
  name starts, which is what editors show for the rule.
- **`animation-delay` or `transition-duration` alone**: these match the
  property prefix and are reported; if a duration is intentionally zero, the
  safe-value list skips `0`, `0s`, `0ms`, `none`.

## Verify

```bash
python3 scripts/motion_audit.py --self-test
```

The self-test checks that commented-out motion, guarded rules and
`animation: none` are ignored, that unguarded `transition` and
`scroll-behavior` are caught at the right lines, and that a guard-only file
yields no findings.

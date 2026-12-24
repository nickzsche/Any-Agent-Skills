---
name: focus-ring-audit
description: Use when CSS focus rules may remove the keyboard focus indicator without a replacement.
---

# Focus Ring Audit

Scans CSS/SCSS for rules that set `outline: none` or `outline: 0` on `:focus`
selectors without adding a replacement indicator (`box-shadow`, `border`,
`background`). Also flags `outline: none` on non-focus selectors as a warning,
since it can disable the browser default ring everywhere.

## When to use

- WCAG 2.4.7 (Focus Visible) review of a stylesheet or component library.
- Before shipping a design-system reset that strips outlines.
- A keyboard user reports "I can't see where I am" after a redesign.
- Reviewing a PR that touches `:focus` or global resets.

Not for: computed-style checks in a live browser (this is static source only),
contrast of the focus color, or focus order/trap issues in JS.

## Inputs

- One or more `.css`/`.scss`/`.sass` files or directories.
- Optional `--ext` to change the scanned extensions (default `.css,.scss,.sass`).

## Steps

1. Run `python3 scripts/focus_audit.py path/to/styles` (or individual files).
2. Treat `[error]` lines as must-fix: a `:focus` rule removes the outline and
   nothing in the same block replaces it.
3. Confirm `[warn]` lines: `outline: none` outside `:focus` (common in resets)
   is usually fine only if a later `:focus-visible` rule restores an indicator.
4. Acceptable patterns are skipped automatically: a same-block `box-shadow:`,
   `border:`, `background:` or `text-decoration:`, and
   `:focus:not(:focus-visible)` mouse-only suppression.
5. Fix by adding a visible indicator in the same rule, e.g.
   `box-shadow: 0 0 0 3px #06c`, then re-run until `0 errors`.

## Expected output

Lines of the form `file:lineno: [error|warn] message`, then
`N files, E errors, W warnings`. Exit 1 when errors > 0.

## Worked example

`examples/buttons.css`:

```bash
$ python3 scripts/focus_audit.py examples/buttons.css
examples/buttons.css:2: [error] removes outline with no replacement: .btn:focus
examples/buttons.css:15: [warn] outline removed outside a :focus rule: .legacy-button

1 files, 1 errors, 1 warnings
```

`.btn:focus` kills the ring with nothing to replace it — error. The
`:focus-visible` rule with `box-shadow` passes, the `:not(:focus-visible)` rule
is skipped, and `.legacy-button` is only a warning (it strips the outline on a
non-focus selector).

## Failure cases

- **Nested at-rules**: `@media` blocks are descended into by the brace scanner,
  and the reported selector is the inner selector; the reported line is the
  line of the `{`, not the property.
- **Preprocessor nesting** (`.btn { &:focus { outline: none } }`) has the same
  brace handling, so inner rules are checked, but the selector shown is `&:focus`,
  not the expanded selector.
- **Variables/mixins**: `outline: $none` or a mixin call is not recognized;
  only literal `none`/`0`.
- **Replacement must be in the same block**: a `:focus` rule that removes the
  outline and relies on a sibling `:focus-visible` rule for the ring is still
  an error here — that is the common reset pattern; decide if it is intentional.
- **Shorthand with color**: `outline: 0 solid red` matches the `0` check as a
  removal; inspect manually if you use zero-width outlines as spacers.
- **SCSS comments** `//` are not stripped, only `/* */`.

## Verify

```bash
python3 scripts/focus_audit.py --self-test
```

Runs the analyzer on one CSS string containing a bare `:focus` removal (error),
three accepted patterns, a non-focus `outline: none` (warn), and an `@media`
nested removal (error); asserts the exact error/warning counts. Prints
`self-test ok`.

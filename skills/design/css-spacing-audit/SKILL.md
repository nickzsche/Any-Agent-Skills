---
name: css-spacing-audit
description: Use when checking CSS spacing values for off-grid pixels against a 4px/8px design grid and you want file:line evidence plus a value summary.
---

# CSS Spacing Audit

A stylesheet drifts off its spacing scale one `padding: 10px` at a time. This scans
CSS files for `margin`, `padding`, `gap` (and their longhands), converts `rem` using a
configurable base, and reports every value that is not a multiple of the grid, with
file and line numbers and a summary by value.

## When to use

- Auditing a codebase before migrating to design tokens or a spacing scale.
- Reviewing a PR that adds hand-picked pixel values instead of tokens.
- Checking that a new page uses the 4px/8px grid consistently.
- Finding the magic numbers behind an inconsistent layout.
- Establishing the baseline before/after a spacing cleanup.

Skipped: values using `var()`, `calc()`, percentages, `em`, `vw/vh`, and `0` (zero is
always on-grid). Not for: visual spacing review, font sizes, border-radius or layout
correctness.

## Inputs

- One or more CSS files or directories (directories are scanned recursively for
  `*.css`).
- Optional `--grid G` — spacing grid in px (default 4).
- Optional `--base B` — px per rem (default 16).
- Optional `--json` for machine-readable output.

## Steps

1. **Run the audit**:

   ```bash
   python3 scripts/css_spacing_audit.py styles/ --grid 4
   ```

2. **Read each hit**: `file:line property: value (= Npx, off 4px grid)`. `1.1rem`
   becomes `17.6px`, which is off the 4px grid; `0.5rem` = 8px passes.
3. **Triage**:
   - Round to the nearest grid multiple if the intent was approximate.
   - Replace fixed px with a spacing token if the project has tokens.
   - Keep intentional off-grid values (hairline borders are not spacing, but e.g.
     optical nudges like `margin: -1px` do show up) — note them rather than blindly
     changing.
4. **Fix top offenders by frequency** (the summary lists each off-grid value and its
   count) and re-run until `Clean: ...`.
5. **If the project uses an 8px grid**, pass `--grid 8`; combined with `--base 16`,
   `0.5rem` (8px) still passes while `0.25rem` (4px) becomes off-grid.
6. **Ignore generated files** by passing specific source paths instead of a directory
   containing `dist/`.

## Expected output

```
styles.css:7 padding: 10px (= 10px, off 4px grid)
styles.css:7 padding: 15px (= 15px, off 4px grid)
styles.css:9 gap: 1.1rem (= 17.6px, off 4px grid)
3 off-grid value(s) in 1 file(s): 1.1rem x1, 10px x1, 15px x1
```

Exit status: 0 when all spacing values are on-grid, 1 when off-grid values exist,
2 on unreadable paths or non-positive grid/base.

## Worked example

`examples/styles.css` has one clean card rule and one tight variant with `10px`,
`15px` and `1.1rem`:

```bash
$ python3 scripts/css_spacing_audit.py examples/styles.css
examples/styles.css:7 padding: 10px (= 10px, off 4px grid)
examples/styles.css:7 padding: 15px (= 15px, off 4px grid)
examples/styles.css:9 gap: 1.1rem (= 17.6px, off 4px grid)
3 off-grid value(s) in 1 file(s): 1.1rem x1, 10px x1, 15px x1
```

`padding: 16px`, `margin: 12px 0`, `gap: 8px` and `margin: 0.5rem` (8px) all pass, and
the `width: calc(100% - 13px)` declaration is ignored because it is not a spacing
property. Fixing the three hits to `padding: 12px 16px` and `gap: 1rem` clears the
report.

## Failure cases

- **`calc()`/`var()` values** are skipped entirely, even if the fallback is off-grid —
  resolve tokens manually if the audit matters.
- **Multi-value shorthand** is checked value by value: `margin: 10px 16px` flags the
  `10px` only.
- **Negative values** (`margin: -3px`) are flagged as off-grid; optical negative nudges
  may be intentional.
- **CSS-in-JS / SCSS variables** (`margin: $space-md`, `gap: spacing(2)`) have no unit
  and produce no hits; the audit only sees literal px/rem.
- **Comments and strings** containing `padding: 5px` still match the regex — rare in
  CSS, but remove commented-out declarations if the noise matters.
- **`rem` base** is 16px by default; a project with `html { font-size: 62.5% }` (10px
  base) should pass `--base 10`.
- **Non-CSS files** are skipped by directory scans; passing a `.scss` file explicitly
  will still scan it as text.

## Verify

```bash
python3 scripts/css_spacing_audit.py --self-test
```

Asserts off-grid detection for `10px`, `15px` and `1.1rem`, acceptance of `16px`,
`8px`, `12px` and `0.5rem`, `calc()`/`var()` skipping, `--base` scaling, directory
recursion over two files, per-value summary counts, rendering, JSON output and
missing-path errors.

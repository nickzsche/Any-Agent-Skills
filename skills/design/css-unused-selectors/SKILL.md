---
name: css-unused-selectors
description: Use when a stylesheet has grown and you want the selectors that match nothing in a given HTML page, to delete them safely.
---

# CSS Unused Selectors

Lists the selectors in a stylesheet that match no element in a given HTML
page, so they can be deleted or moved. It checks a single page; a selector
may be unused there but live on another page. Simple selectors only —
pseudo-classes and @-rule contents are skipped.

## When to use

- Pruning a legacy stylesheet before a redesign.
- Checking which rules a landing page actually needs for a critical-CSS
  inline block.
- After removing a component, confirming its styles are now dead.

Not for: multi-page dead-CSS analysis (run it per page and intersect) or
dynamic selectors added by JavaScript at runtime.

## Inputs

Paths to the CSS file and one HTML file. `--json` for `{used, unused,
total}`.

## Steps

1. Save the page's rendered HTML (view-source is fine for static markup).
2. Run `python3 scripts/css_unused.py style.css page.html`.
3. Delete the listed selectors from a copy of the stylesheet and re-render
   the page to confirm nothing changed.
4. Repeat for every page template before deleting anything shared.

## Expected output

A count line and the list of unused selectors.

## Worked example

`examples/style.css` and `examples/page.html` (a body, `#main.card`):

```bash
$ python3 scripts/css_unused.py examples/style.css examples/page.html
1 of 4 selectors unused on this page:
  .gone
```

`body`, `.card` and `#main` match; `.gone` does not. `a:hover` and the
`@media` block are skipped and not counted.

## Failure cases

- **Descendant selectors** (`nav a`): only the last part is tested against
  the page, so `nav a` counts as used if any `a` exists — a false negative
  for dead code.
- **Pseudo-classes** (`:hover`, `:focus`, `::before`) are skipped entirely.
- **Runtime-added classes** (modals, tooltips) appear unused but are live;
   check the JavaScript before deleting.
- **Multiple pages**: a selector unused on one page may be used on another;
   never delete from a single-page result.

## Verify

```bash
python3 scripts/css_unused.py --self-test
```

The self-test checks that `.gone` is reported, `body` / `.card` / `#main`
are used, and that `:hover` and `@media` rules are ignored.

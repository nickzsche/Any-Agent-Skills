---
name: word-budget-per-section
description: Use when a Markdown document's sections need word counts checked against budgets.
---

# Word Budget Per Section

Counts words per Markdown heading section (plus the preamble) and flags sections
or the whole document that exceed a word budget. Code fences are skipped. It
measures length only — it does not judge quality or reading time.

## When to use

- A style guide says "no section over 300 words" and you need to enforce it.
- Editing a README or policy doc where some section has ballooned.
- Deciding where to split a long page into sub-pages.
- Checking a translated or generated document against length constraints.

Not for: CJK languages (word splitting by whitespace/letters is wrong there),
HTML-only pages, or per-paragraph budgets. Markdown only.

## Inputs

- Path to a `.md` file.
- `--budget` max words per section.
- `--total` max words overall.
- Optional `--json`.

## Steps

1. Run with `--budget` (per-section) and/or `--total`.
2. Sections are split at every `#`-level heading; text before the first heading
   is the `(preamble)` section with level 0.
3. Each line shows word count, heading depth (`#`), and the heading; `OVER`
   marks a section above `--budget`.
4. Code fences are ignored; inline code and links count as their visible words.
5. Trim or split the flagged sections, re-run until exit code 0.
6. Use `--json` to feed a lint step in CI.

## Expected output

`total words` (with budget if set), one line per section, and a final
`total over by N words` when the document budget is exceeded. Exit code 1 on
any over-budget section or total, 0 otherwise.

## Worked example

```bash
$ python3 scripts/word_budget.py examples/guide.md --budget 30 --total 60
Word budget: examples/guide.md
total words      71 (budget 60)
      0  - (preamble)
      7  # Shipping policy
     22  ## Returns
     42  ## International orders  OVER
total over by 11 words
```

The international-orders section is 42 words against a 30-word budget, and the
document total of 71 exceeds 60 by 11 words.

## Failure cases

- **Heading levels are not hierarchical**: every heading starts a new section
  regardless of level, so a `##` subsection does not nest under its `#`; that is
  intended for a flat section budget.
- **Setext headings** (`Title\n=====`) are not recognised — use `#`.
- **Code fences**: only triple-backtick fences are skipped; indented code blocks
  count toward words. Unclosed fences swallow the rest of the document.
- **Frontmatter** (`---` YAML block at top) counts as preamble words; add
  `budget` room or strip it first.
- **Hyphenated and numeric tokens** count as one word each; URLs count as one.
- **Word budget only, not character**: long words still count as one.

## Verify

```bash
python3 scripts/word_budget.py --self-test
```

The self-test parses a document with a preamble, two headings, and a code fence:
asserts per-section counts `[0, 3, 2, 4]`, total 9, that only the 4-word section
is over a budget of 3, the total-over flag at 6, and that a `None` budget flags
nothing.

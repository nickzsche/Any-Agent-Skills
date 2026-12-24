---
name: acronym-first-use
description: Use when checking that acronyms in docs are expanded at first mention.
---

# Acronym First Use

Scans Markdown/plain-text files for uppercase acronyms (2–7 characters) and
checks that each one is expanded on its first occurrence, in either
`Full Words (ACR)` or `ACR (Full Words)` form. Code fences are skipped, and a
built-in ignore list covers acronyms considered common (PDF, URL, HTTP...).

## When to use

- Editing a technical doc that has accumulated acronyms without definitions.
- Pre-publish review of a README, runbook, or spec for new readers.
- Checking a translated or copy-pasted section where the expansion was left
  behind.
- Enforcing a style-guide rule in CI over `docs/`.

Not for: acronyms whose expansion you want stored in a glossary (use
glossary-from-source), checking all-caps words in code, or acronyms defined in
a linked glossary — this only looks at the same line.

## Inputs

- One or more `.md`, `.markdown`, `.txt`, `.rst` files or directories
  (override with `--ext`).
- Optional editing of the `IGNORE` set in the script for project-specific
  common acronyms.

## Steps

1. Run `python3 scripts/acronym_audit.py docs/ README.md`.
2. Each hit is `file:line: WORD used before expansion` — go to that line.
3. Either expand it at first use (`Service Level Agreement (SLA)`) or, if the
   acronym is common enough for your audience, add it to `IGNORE` in the script
   (justify the addition in review).
4. Re-run until `0 undefined acronyms` and exit 0.
5. Note: only the first occurrence is evaluated. If a file uses `SLA` on line 2
   and expands it on line 5, line 2 is flagged — move the expansion up.

## Expected output

`file:line: WORD used before expansion` per hit, then
`N files, M undefined acronyms`. Exit 1 when any are found.

## Worked example

`examples/guide.md`:

```bash
$ python3 scripts/acronym_audit.py examples/guide.md
examples/guide.md:3: SLA used before expansion
examples/guide.md:6: CDN used before expansion

1 files, 2 undefined acronyms
```

Line 2 mentions "the SLA header", and its expansion only appears on line 3; the
same for CDN on line 5 with the expansion on line 6. Reordering the sentences
(expansion first) makes the scan clean.

## Failure cases

- **Expansion on another line**: the definition check looks within the same
  line only. A definition on the next line counts as undefined; put them on the
  same line.
- **Plural forms**: `APIs` is checked as `API` if the base was seen; a plural
  that appears before the base acronym is checked as-is.
- **Headed abbreviations**: `API` and similar common ones are in `IGNORE` and
  never flagged; a project-specific abbreviation needs adding to `IGNORE`.
- **Numbers in acronyms** (`ISO8601`, `HTTP2`) match the pattern; a trailing
  digit is part of the token.
- **Lowercase or camel-case abbreviations** (`pH`, `iPaaS`) are not matched.
- **Code blocks** are skipped via triple backticks; inline `code spans` are
  not, so `SLA` inside backticks on a prose line will be reported.
- **Words like "I", "A", "OK"** are single letters or ignored; all-caps
  emphasis in headings can be false positives.

## Verify

```bash
python3 scripts/acronym_audit.py --self-test
```

Asserts one undefined `SLA` when the expansion comes after use, zero when the
expansion comes first, fenced code blocks skipped, a `(Full Words)` and a
`Full Words (ACR)` form accepted, and a temp-file end-to-end check. Prints
`self-test ok`.

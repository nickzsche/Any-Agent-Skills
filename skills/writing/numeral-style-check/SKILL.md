---
name: numeral-style-check
description: Use when prose needs numerals checked against a style guide before publishing.
---

# Numeral Style Check

Flags numbers in prose that break common style rules: sentences starting with
a numeral, small numbers that should be spelled out, missing space before a
unit, and a space before the percent sign. It does not rewrite the text — it
points at each line and suggests the fix.

## When to use

- Final pass on a document before sending to an editor.
- Checking a draft against a house style guide (AP, Chicago-ish defaults).
- Reviewing translated text that kept the source language's numeral rules.

Not for: tables, code blocks, dates, or references — copy the prose into a
file without those first.

## Inputs

- `--file` a text or Markdown file, or `--text` for a short snippet.
- `--spell-max` largest number to spell out (default 10).
- Optional `--json`.

## Steps

1. Run the script on the prose.
2. Fix `sentence-start` findings first (rewrite the sentence); then
   `spell-out`, then `unit-spacing` and `percent-spacing`.
3. Ignore findings inside code, URLs, version strings or page references —
   the script already skips `page`, `#`, `version` and `v` prefixes but not
   all contexts.
4. Re-run until it prints `no numeral style issues`.

## Expected output

One block per finding: line number, kind, offending token, and the suggested
fix. JSON returns the same as a list.

## Worked example

```bash
$ python3 scripts/numeral_check.py --text "3 people came. They brought 2 dogs weighing 5kg each. About 25 % left."
line    1  percent-spacing   25 %
          Write percent without a space: 25%.
line    1  sentence-start   3
          Rewrite so the sentence does not start with 3, or spell it out.
line    1  spell-out         3  ...3 people came. They brought 2 d...
          Spell out: three.
line    1  spell-out         2  ...3 people came. They brought 2 dogs weighing 5kg each. About...
          Spell out: two.
line    1  unit-spacing      5kg
          Insert a space: 5 kg.
```

"3 people" becomes "Three people", "2 dogs" becomes "two dogs", and "5kg"
becomes "5 kg". The number 25 is above the spell-out threshold so only the
percent spacing is flagged.

## Failure cases

- **Dates and ordinals**: "5 May" is flagged for spelling although it is a
  date; fix manually or raise `--spell-max`.
- **Units without a space by convention** (`%`, `°`) are handled; others like
  `km/h` are only checked for the leading unit.
- **Numbers adjacent to words** (`5kg`) are matched by the unit rule and
  skipped by the spell-out rule, so fix the space first.
- **Hyphenated compounds** ("a 2-year-old") are skipped by the spell-out rule
  because the digit is followed by a hyphen.

## Verify

```bash
python3 scripts/numeral_check.py --self-test
```

Checks a mixed sample: sentence-start on "3", spell-out on 3 and 2, a page
reference skipped, `5kg` unit spacing, and `25 %` percent spacing; a clean
sentence produces no findings.

---
name: bare-number-audit
description: Use when proofreading prose for numbers that end a clause with no unit, currency or comparison.
---

# Bare Number Audit

Finds numbers followed by punctuation or the end of a sentence with no unit,
currency or comparison word attached — the "revenue grew 40 last year" slip.
Numbers followed by a noun ("3 servers") are treated as fine.

## When to use

- Final pass on a report, blog post or status update before publishing.
- Reviewing a draft where figures appear without units or baselines.

## Inputs

- `--text "..."` or `--file path` (UTF-8 plain text).
- Optional `--json`.

## Steps

1. Run `python3 scripts/bare_number.py --file draft.md`.
2. For each flagged number add a unit (`40 %`, `$12`) or a baseline
   (`from 30 to 40`).
3. Re-run until `bare` is 0. Years and ordinals are ignored.

## Expected output

Total number count, bare count and each bare number with surrounding context.

## Worked example

```bash
$ python3 scripts/bare_number.py --text "Revenue grew 40 last year, from 30 to 40."
numbers           3
bare              2
          40   ...Revenue grew 40 last year, from 30...
          40   ...grew 40 last year, from 30 to 40....
```

The first `40` is followed by "last", which is not a unit, and the second
ends the sentence — write `40 %` both times. The `30` in "from 30 to" is
left alone because a comparison word follows it.

## Failure cases

- **Noun = unit assumption**: "grew 40 points" is never flagged even if the
  real unit was percent; the audit finds missing units, not wrong ones.
- **A range that ends the sentence** ("from 30 to 40.") flags the last number;
  that is the rule working as designed — write the unit on it.
- **Unknown units** (`12 parsecs`) are fine because a word follows the number;
  a wrong known unit (`12 kg` for `12 g`) is never caught.

## Verify

`python3 scripts/bare_number.py --self-test` prints `self-test ok`.

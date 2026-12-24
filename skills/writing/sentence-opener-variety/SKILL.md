---
name: sentence-opener-variety
description: Use when prose starts too many sentences with the same word and needs an opener audit.
---

# Sentence Opener Variety

Counts the first word of every sentence in a markdown or plain-text file and
flags openers used above a threshold, plus back-to-back repeats. Ignores
headings and fenced code blocks. It does not score style overall or detect
repeated sentence *lengths* — use a readability check alongside it.

## When to use

- A draft reads monotonous and you want to know why before rewriting.
- A style rule says "no more than N sentences may start with 'The'".
- Reviewing AI-generated or non-native prose that leans on a few openers.

Not for: code, poetry, or languages where the first token is not a word
(the regex only matches Latin letters and apostrophes).

## Inputs

- `--text` path to a `.md` or `.txt` file.
- `--threshold` report an opener used at least this many times, default 3.
- Optional `--json`.

## Steps

1. Run the tool on the draft.
2. Rewrite the flagged sentences so the opener changes — lead with the
   subject's action, a time phrase, or a dependent clause.
3. Re-run; aim for no opener above the threshold and no consecutive repeats.
4. Read the paragraph aloud once; the metric is a proxy, not the goal.

## Expected output

Sentence and distinct-opener counts, the overused openers with counts, and
each consecutive repeat with its sentence number and opening words.

## Worked example

```bash
$ python3 scripts/opener_variety.py --text examples/sample.md
6 sentences, 2 distinct openers
overused openers: the×5
consecutive repeats:
  sentence 2 starts with 'the': The dog ran across the yard.…
  sentence 3 starts with 'the': The bird flew away.…
  sentence 6 starts with 'the': The dog barked at it.…
```

Five of six sentences start with "The", and two pairs are back-to-back.
Rewriting sentences 2, 3 and 6 to open with a verb, adverb or time phrase
brings the count under the threshold and breaks the chains.

## Failure cases

- **Sentence splitting on abbreviations** (`e.g.`, `Dr.`) counts a split
  where there is none; the opener of the fragment is usually meaningless and
  inflates the distinct count rather than hiding a repeat.
- **Headings and code blocks** are removed before counting; a heading that
  is a full sentence is not audited.
- **Threshold below 2** reports almost everything; keep it at 3 or higher.
- **Non-Latin scripts** yield empty openers and are skipped silently.

## Verify

```bash
python3 scripts/opener_variety.py --self-test
```

Checks opener counts and consecutive repeats on a six-sentence sample,
heading and code-block exclusion, and a no-repeat case.

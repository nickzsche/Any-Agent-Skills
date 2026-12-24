---
name: cloze-deletion-picker
description: Use when making Anki cloze cards from a sentence and deciding which word to blank out.
---

# Cloze Deletion Picker

Picks content words from a sentence (longest first, function words removed) and
renders the masked card text. It is a heuristic, not a linguist: it does not
know which word is the key fact.

## When to use

- Turning textbook sentences into cloze (fill-in-the-blank) cards in bulk.
- Avoiding the "blank out half the sentence" anti-pattern.

## Inputs

- `--sentence` one sentence, no line breaks.
- `--max-cloze` maximum deletions per card (default 1; 2 is the practical cap).
- Optional `--json`.

## Steps

1. Split source text into single sentences.
2. Run `python3 scripts/cloze.py --sentence "..."`.
3. Make a card from the `masked` line; if the picked word is not the fact you
   want to test, blank that word manually instead.
4. Keep one fact per card. Two deletions on one card make it fail as a
   "either-or" recall.

## Expected output

Content-word count, the chosen cloze word(s) and the masked card text.

## Worked example

```bash
$ python3 scripts/cloze.py --sentence "The mitochondria is the powerhouse of the cell."
content words   3
cloze           mitochondria
card            The _____ is the powerhouse of the cell.
```

"mitochondria" is picked as the longest content word and becomes the single
deletion; "powerhouse" stays visible as context.

## Failure cases

- **Key fact is a short word** ("DNA replicates semi-conservatively") — the
  longest-first rule blanks "semi-conservatively", not "DNA"; override manually.
- **Sentence with 25+ content words**: rejected; split it into two sentences.

## Verify

`python3 scripts/cloze.py --self-test` prints `self-test ok`.

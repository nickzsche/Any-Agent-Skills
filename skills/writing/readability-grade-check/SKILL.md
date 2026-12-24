---
name: readability-grade-check
description: Use when a draft needs a Flesch reading-ease score and US grade level before publishing.
---

# Readability Grade Check

Computes Flesch reading ease, Flesch-Kincaid grade level, average sentence
length, and the count of overlong sentences from a text or Markdown file. It
uses a syllable-count heuristic, so treat the scores as relative guidance, not
an exact linguistics measurement.

## When to use

- Deciding whether a customer-facing policy, README, or help article is pitched
  at the right reading level (grade 7-8 for general audiences).
- Comparing two drafts of the same page to see whether a rewrite actually got
  simpler.
- Flagging rhetorical sentences longer than 25 words during an edit pass.
- Checking a plain-language requirement (e.g. "aim for grade 9 or lower").

Not for: legal certification, non-English text, or code-heavy docs — code
blocks are stripped, but tables and identifiers skew word counts.

## Inputs

- Path to a `.md` or `.txt` file. Python 3 stdlib only.
- Optional `--json` for the same numbers as a dictionary.

## Steps

1. Run the script with the draft path.
2. Read `words/sentence` and `syllables/word` — they drive both scores.
3. Compare `grade level` against the target audience. A grade of 10.6 like the
   sample means a general-audience reader needs 10th-grade schooling.
4. Below ~50 reading ease (or grade above 10) highlights the worst offenders:
   cut a subordinate clause per sentence and swap Latinate verbs for plain ones.
5. Re-run on the revision and keep the edit only if ease went up and meaning
   survived.

## Expected output

One block of labelled numbers: word count, sentence count, words per sentence,
syllables per word, reading ease, grade level, and the number of sentences over
25 words. `--json` returns `flesch_reading_ease`, `flesch_kincaid_grade`, and
the supporting counts.

## Worked example

```bash
$ python3 scripts/readability.py examples/draft.md
Readability: examples/draft.md
words             62
sentences         5
words/sentence    12.4
syllables/word    1.81
reading ease      41.4 (0 hard .. 100 easy)
grade level       10.6 (US school grade)
long sentences    0 (>25 words)
```

The draft averages only 12.4 words per sentence and has no sentence over 25
words, yet lands at grade 10.6 because of multi-syllable words —
"exceptional", "circumstances", "nevertheless", "authorise", "discretion" —
pushing syllables per word to 1.81. Shortening sentences alone would not fix
it; swapping those words would.

## Failure cases

- **Syllable heuristic**: it undercounts irregular words ("queue" → 1,
  "business" → 2) and proper nouns. Use scores for comparison, not citation.
- **Abbreviations and numbered lists** split into extra sentences, lowering
  words/sentence; strip list sections if scoring prose.
- **Very short text** (< 50 words) gives unstable scores; add context before
  judging.
- **Markdown markup** is stripped shallowly (headings, bold, code fences); HTML
  tags inside the file will still count as words.
- **Empty file**: `sentences` is reported as 1 to avoid division by zero and
  the scores are meaningless.

## Verify

```bash
python3 scripts/readability.py --self-test
```

The self-test checks syllable counts (`readability` → 5, `sentence` → 2), the
three-sentence sample's word count and ease range, and that a dense sentence
scores a higher grade than a simple one. Re-run `--json` on the sample and
confirm the numbers match the text output.

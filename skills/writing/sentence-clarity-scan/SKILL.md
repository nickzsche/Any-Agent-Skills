---
name: sentence-clarity-scan
description: Use when prose (docs, READMEs, policies, articles) reads heavy and you need evidence about why before rewriting it. Measures sentence length, passive constructions, nominalisations and reading ease, and names the worst offenders by line.
---

# Sentence Clarity Scan

"Reads a bit dense" is not feedback anyone can act on. This turns it into numbers: which
sentences are too long, how much nominalisation is padding the paragraph, how often the
passive hides the actor — with line numbers so the rewrite starts from the worst offenders.

## When to use

- Documentation or policy text has been called hard to read and you need specifics.
- Before/after a rewrite, to see that it actually got clearer.
- Reviewing a colleague's writing without arguing about taste.
- Translation or plain-language work where long sentences and passive voice multiply.

Not for: fiction, marketing copy (deliberate rhythm is not a defect), or grading an author.
Also not a substitute for reading it: a paragraph can pass every metric and still be empty.

## Inputs

- One or more plain-text or markdown files (code fences and inline code are ignored).
- Optional thresholds: `--max-avg 20` (average words per sentence), `--max-long 0.15`
  (share of sentences over 25 words).

## Steps

1. Scan the file:

   ```bash
   python3 scripts/clarity_scan.py README.md
   ```

2. Fix in this order — biggest gain per edit:
   - **Sentences over 25 words** (listed with line numbers): split at the first `and`/`which`/
     `that` boundary or turn the tail into its own sentence. Aim under 20 words.
   - **Passive constructions** (`was written by`, `is required`): name the actor when it
     matters ("the service validates the token", not "the token is validated").
   - **Nominalisations** (`implementation of the calculation`): turn the buried verb back
     into a verb ("calculate", "implement").
   - **Wordy pairs** (`in order to`, `due to the fact that`, `at this point in time`).
3. Re-run. Diff the summary before/after and keep the version whose numbers improved without
   losing information. Deleting content to shorten sentences is not a rewrite.
4. Spot-check two rewritten sentences in the real document — metrics improve fastest on
   numbers, truest on reading the thing.

## Expected output

```
examples/heavy.md
  sentences        4   words 104
  avg sentence     26.0  (target <= 20)  FAIL
  sentences >25w   3 (75.0%)  target <= 15%  FAIL
  passive-ish      7  ['are correctly applied', 'be performed', 'is maintained', ...]
  nominalisations  9.6 per 100 words  ['application', 'configuration', 'documentation', ...]
  wordy phrases    ['at this point in time', 'due to the fact that', 'in order to', ...]
  Flesch ease      34.8
  longest sentences
    L1  33w  "The implementation of the configuration of the service is required ..."
```

Exit code 0 when thresholds pass, 1 otherwise.

## Worked example

`examples/heavy.md` holds four sentences of typical policy prose (avg 26.0 words, 3 of 4
sentences over 25 words, 9.6 nominalisations per 100 words — both thresholds fail).
Rewritten as six short sentences:

```
  sentences 6   words 46   avg sentence 7.7 (ok)   sentences >25w 0 (ok)
  passive-ish 1   nominalisations 2.2 per 100 words   Flesch ease 68.5   exit 0
```

Nothing was dropped: every clause survived as its own sentence, and the hidden actor
(`the operator`) is now named in the first one.

## Failure cases

- **Code, CLI output and tables** inside markdown distort word counts. The scanner strips
  fenced blocks but not inline tables; ignore table rows if the share is high.
- **Technical terms with hyphens** (`read-only`, `end-to-end`) count as one word; that is
  intended. Long tokens in German or Turkish agglutination inflate "hard word" counts — read
  Flesch as a trend, not an absolute grade, outside English.
- **Legally required phrasing** may need passive constructions ("the notice shall be deemed
  served"). Flag those lines and leave them: a clearance win is not worth a legal rewrite.
- **Short sentences can still be unclear.** If metrics pass and readers still ask questions,
  the problem is missing context, not sentence length — stop editing for metrics.

## Verify

```bash
python3 scripts/clarity_scan.py --self-test
```

Asserts: a four-sentence heavy sample fails both thresholds with the right offender count;
a split version passes; code fences are excluded; and a one-sentence file does not divide by
zero.

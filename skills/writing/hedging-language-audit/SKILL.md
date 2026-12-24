---
name: hedging-language-audit
description: Use when counting hedging and filler words that weaken a draft's claims.
---

# Hedging Language Audit

Counts hedges ("may", "might", "could", "possibly", "somewhat", "I think"),
weakened verbs and filler phrases in a draft and reports them per 1,000 words
with the top offenders and their lines. Use it before sending a persuasive
piece; hedges are fine in a risk section, not in a conclusion.

## When to use

- Trimming a proposal, landing page or exec summary that reads unsure.
- Checking a draft against a house style with a hedge budget.
- Comparing two drafts to see which states its claims more directly.

Not for: academic hedging conventions (different rules), or removing genuine
uncertainty that must stay.

## Inputs

- A plain-text or Markdown file passed as the positional argument.
- Optional `--per-words` budget (default 2000) and `--json`.

## Steps

1. Save the draft as `.txt` or `.md`.
2. Run the script on it.
3. Read the rate first: under ~3 per 1,000 words is confident, 3–8 reads
   hesitant, over 8 reads evasive.
4. Cut the listed lines' hedges unless the sentence is a real caveat; prefer
   the plain verb ("reduces" over "may help to reduce").
5. Re-run; aim for the rate to drop by half. Leave hedges where uncertainty
   is the point.

## Expected output

Word count, hedge count, hedges per 1,000 words, verdict, then the top
offending lines with the matched hedges.

## Worked example

```bash
$ python3 scripts/hedge_audit.py examples/draft.txt
words            38
hedges           6
per 1000 words   157.9
verdict: evasive
top lines:
  L1: may
  L2: might, could
  L3: possibly, i think
  L4: somewhat
```

The 38-word example has 6 hedges — extreme on purpose. Cutting "may",
"might" and "could" from L1–L2 and "possibly" from L3 drops the rate to 52.6
per 1,000; the remaining "I think" is a real opinion and can stay.

## Failure cases

- **Empty or whitespace-only file** prints `0 words` and exits 1.
- **Non-English text** — the pattern list is English only; other languages
  report 0 hedges and a misleading `confident` verdict.
- **Quoted speech** — hedges inside a quote are the speaker's, not the
  draft's; the script cannot tell, so skip those lines by eye.
- **A legitimate caveat section** scores as evasive; audit the conclusion
  separately if needed.

## Verify

```bash
python3 scripts/hedge_audit.py --self-test
```

Checks the hedge pattern on known hedges and non-hedges ("mayor" is not
"may"), the per-1,000 maths, and the empty-file exit code.

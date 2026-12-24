---
name: survey-open-text-coding
description: Use when free-text survey answers are a wall of comments and someone wants "the themes" out of them. Codes responses into a scheme with counts, separates frequency from severity, and reports a defensible summary instead of a few memorable quotes.
---

# Survey Open-Text Coding

The loudest comment is not the common one, and the memorable quote is usually written by one
person. This codes free-text answers into a scheme with counts, so the summary defends itself
against "well, everyone said…".

## When to use

- Open-text answers from a survey, feedback form, support exit reason or NPS follow-up.
- Preparing a report where quantity of complaint matters (which of these 12 issues to fix).
- Deciding whether "the onboarding is confusing" is three people or forty.
- Re-analysing an old survey before a redesign.

Not for: statistical inference from a non-probability sample (state the limitation), sentiment
scoring across languages without a native reader, or replacing reading the responses.

## Inputs

- The responses with a stable id per respondent (never strip ids — counts need identity).
- Any metadata: segment, tenure, product used, NPS score band.
- Sample size and how the responses were solicited (invite vs in-product prompt).

## Steps

1. **Read a random 20–30 first, without coding**, to draft a code scheme. Codes should name
   the *issue*, not the wording ("time to first value", not "I was lost").
2. **Keep a residual code** (`other / unclear`) so ambiguous text is not forced into a code,
   and so the scheme's coverage is measurable.
3. **Code each response** with all codes that apply (multi-label is normal), and record
   whether the respondent mentions it as a *blocker*, *annoyance* or *praise*. One response
   can be both a complaint and a compliment.
4. **Count distinct respondents per code.** Report `n` and percentage of responses, and where
   useful the segment breakdown. Never count a single response twice for the same code
   (a rant that mentions a bug four times is one respondent).
5. **Separate frequency from severity.** A rare blocker ("cannot export invoices") outranks
   a common annoyance ("the logo is big"). Present both: `n` and the severity mix.
6. **Quote with attribution**: pick quotes that are typical of the code, not the wittiest
   one. One quote per code, from a respondent whose answer matches the code's core.
7. **State what you did not code.** Build the residual count explicitly: "14 responses (6%)
   did not map to a code; examples below". A residual that is large means the scheme is
   missing something.
8. **Second pass on a sample**: re-code 10% blind after a day and count disagreements with
   yourself (or a colleague). Report agreement honestly; if it is below ~80%, merge or
   clarify codes.

## Expected output

```
n = 234 open-text responses (invite sample, 3 weeks, no weighting)

code                              n    %     blocker  annoyance  praise  example id
onboarding time to first value   61  26.1%      12        47        2    R-0188
pricing / plan clarity           44  18.8%       6        37        1    R-0041
exports missing formats          22   9.4%      19         3        0    R-0207
support response time            14   6.0%       2        11        1    R-0122
speed on large accounts          12   5.1%       4         8        0    R-0098
other / unclear                  14   6.0%      -          -        -    -

most severe (blocker count): exports missing formats (19) — narrow but blocking
most common (n): onboarding time to first value (61) — mostly annoyance
re-code check: 24 responses, agreement 88% (2 disagreements merged into "plan clarity")
```

## Worked example

234 responses, 26% mention onboarding — but 47 of those 61 are *annoyance* and 12 are
blockers. Exports are mentioned by only 22 respondents, yet 19 of them call it a blocker and
it is the only code where churn-adjacent language appears ("we had to switch"). Which to
fix first is now a decision with data behind it, rather than whichever complaint was loudest
in the meeting.

## Failure cases

- **Non-response bias**: in-product prompts reach angry users and enthusiasts
  disproportionately. Report the solicitation method and do not present percentages as
  "of all customers".
- **A code with one powerful quote**: highlights the fifth-mentioned issue. Always show `n`
  next to any quote in the deck.
- **Leading the coder**: coding from memory of the top complaint inflates its count. Read in
  randomised order and code the residual honestly.
- **Multilingual responses**: forced codes across languages hide cultural framing differences
  (a polite Japanese "it would be better if…" is often a strong complaint). Have one fluent
  reader per language, and code language as a segment.
- **Small n per code** (<5): report as "a few" and do not percentage it — 2/234 is a data
  point, not a theme.

## Verify

- Sum of codes' `n` can exceed total responses (multi-label) but no single code exceeds the
  response count.
- Every quote in the summary is tied to a respondent id, and that id's answer supports it.
- Residual count is reported with examples; nothing was forced into a code to make the
  scheme look complete.
- A second coding pass on a 10% sample reproduces the scheme at high agreement, with
  disagreements resolved and stated.
- The severity mix is shown for the top three codes, so frequency alone never decides.

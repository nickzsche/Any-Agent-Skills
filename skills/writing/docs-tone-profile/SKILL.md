---
name: docs-tone-profile
description: Use when documentation drifts in voice across pages, or a doc set must match a chosen register (tutorial, reference, apology note). Profiles the existing tone, compares pages, and rewrites the outliers to the dominant style.
---

# Docs Tone Profile

Mixed voice is why docs feel unreliable even when they are accurate: one page says "just run
it", the next says "the operator is required to invoke the utility". This skill profiles the
tone quantitatively across files and rewrites the outliers toward the dominant register.

## When to use

- A documentation set written by several people (or by an agent in bursts) reads
  inconsistently.
- Onboarding: new writers need the house style shown, not described.
- A specific register is required: reference pages should be flat; incident postmortems
  honest; a customer apology note contrite and specific.
- Reviewing AI-written pages that all sound slightly the same but not like the house.

## Inputs

- The doc files (markdown, plain text).
- Optional: the target register — `reference` (impersonal, terse), `tutorial` (second
  person imperative), `postmortem` (past tense, blameless, specific), `apology` (first
  person plural, ownership, remedy).
- Optional: a page or two you consider canonical.

## Steps

1. **Profile, do not eyeball.** For each file measure: person (I/we/you), imperative ratio
   (sentences starting with a verb), modal count (`must`/`should`/`can`/`may`), hedge count
   (`perhaps`, `maybe`, `it seems`), sentence length, and how many concrete nouns (commands,
   file names, numbers) versus abstractions.
2. **Mark the outliers.** A reference page with 40% imperatives or "we" is off-register; a
   tutorial with "the system shall" is off-register. List files sorted by distance from the
   dominant profile.
3. **Pick the target profile** from the canonical pages (or from the register you were
   given) and write it in numbers: e.g. "reference: 0 first person, fewer than 10% modals,
   avg 14 words, imperative only in examples".
4. **Rewrite outliers in the target register**, changing voice, not facts. Where a sentence
   is genuinely ambiguous about who does what, name the actor instead of matching the
   profile — accuracy outranks consistency.
5. **Re-profile** and confirm the spread narrowed. If the target profile was wrong, the
   spread will not narrow no matter how carefully you edit; revisit the choice.
6. **Record the profile** as a short note in the docs folder (or in the contribution guide)
   so the next writer matches it without being told.

## Expected output

```
register: reference — target profile: 0 first person, <10% modals, avg <=16 words, imperative
only inside examples

file                         we/I  imper  must/should  hedge  avg words  distance
index.md                      38%     2%        9%        1%       19        0.71  OUTLIER
api/auth.md                    0%     4%        6%        0%       14        0.05
api/webhooks.md                0%     1%        5%        0%       15        0.04
guides/quickstart.md          12%    34%       4%        2%       16        0.48  (tutorial, ok)

rewrote: index.md (11 sentences), guides/migrating.md (4 sentences)
re-profile: spread 0.71 -> 0.09
```

## Worked example

A six-page API reference set: `index.md` was written as a tutorial ("let's set up your key")
while the rest is flat reference. Profiling shows 38% first-person in `index.md` against 0%
elsewhere; average sentence length 19 vs 14. Rewriting 11 sentences to the reference register
brings the spread from 0.71 to 0.09 without dropping a single fact — the setup steps moved to
`guides/quickstart.md`, which is a tutorial and keeps the imperatives.

## Failure cases

- **True register mixing is sometimes correct**: a reference page with a small runnable
  example needs imperatives inside the example block. Exclude code blocks from the profile
  or the "fix" will break the examples.
- **An apology note with the reference register** reads like a lawyer wrote it. If the task is
  a customer-facing apology, the target profile is contrite and first-person; do not
  "normalise" it toward the technical pages.
- **Short files distort the average**: a three-sentence page scores wildly. Set a minimum
  sentence count (say 15) before treating a file as an outlier.
- **Rewriting for voice can quietly change meaning**: "the token must be rotated" and "rotate
  the token" differ in obligation strength. Diff every rewritten obligation sentence by hand.
- **Non-English docs**: modal/hedge word lists are English-centric. For other languages,
  profile sentence length and person only, and read the outliers yourself.

## Verify

- Re-running the profile shows the spread narrowed (report the before/after numbers).
- No sentence changed obligation strength: sample the rewritten modals (`must`→`should` is a
  spec change, not a tone change).
- Code blocks and command examples are byte-identical after the rewrite (`diff` on extracted
  blocks).
- The target profile is written down somewhere a future writer will find it.
